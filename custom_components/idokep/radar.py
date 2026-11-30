"""Backend support for the Időkép radar Lovelace card."""

from __future__ import annotations

import json
import logging
import re
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

import aiohttp
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

DATA_RADAR = f"{DOMAIN}_radar"
RADAR_INDEX_URL = "https://www.idokep.hu/radar/eu/frames.json"
RADAR_BASE_URL = "https://www.idokep.hu"
RADAR_UPDATE_INTERVAL = timedelta(minutes=5)
RADAR_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20)
RADAR_API_PATH = f"/api/{DOMAIN}/radar"
RADAR_TILE_API_PATH = f"/api/{DOMAIN}/radar/tile"
RADAR_CARD_RESOURCE_PATH = f"/{DOMAIN}/idokep-radar-card.js"
RADAR_COUNTRY_MASK_PATH = "/assets/radarterkep/hungary-inverse.geojson"
MAX_RADAR_INDEX_BYTES = 2 * 1024 * 1024
MAX_RADAR_ASSET_BYTES = 4 * 1024 * 1024
RADAR_READ_CHUNK_BYTES = 64 * 1024
_RADAR_ASSET_PATTERN = re.compile(
    r"(?:/radar/eu/[A-Za-z0-9_./{}-]+\.(?:png|webp)"
    r"|/assets/radarterkep/hungary-inverse\.geojson)"
)
_RADAR_TILE_QUERY_SAFE = "/{}"


async def _read_limited_response(
    response: aiohttp.ClientResponse, max_bytes: int
) -> bytes | None:
    """Read at most the configured limit plus one byte."""
    body = bytearray()
    while len(body) <= max_bytes:
        remaining = max_bytes + 1 - len(body)
        chunk = await response.content.read(min(RADAR_READ_CHUNK_BYTES, remaining))
        if not chunk:
            return bytes(body)
        body.extend(chunk)
        if len(body) > max_bytes:
            return None
    return None


def _is_radar_asset_path(path: Any) -> bool:
    """Only permit static radar image paths from the Időkép radar directory."""
    return (
        isinstance(path, str)
        and _RADAR_ASSET_PATTERN.fullmatch(path) is not None
        and all(part not in ("", ".", "..") for part in path.split("/")[1:])
    )


def _proxy_url(path: Any) -> str | None:
    """Return a same-origin API URL for a validated Időkép radar asset."""
    if not _is_radar_asset_path(path):
        return None
    return f"{RADAR_TILE_API_PATH}?path={quote(path, safe=_RADAR_TILE_QUERY_SAFE)}"


def _process_radar_index(payload: Any) -> dict[str, Any]:
    """Validate the radar index and rewrite image URLs to the HA backend."""
    if not isinstance(payload, dict):
        raise UpdateFailed("Időkép radar index is not a JSON object")
    grids = payload.get("grids")
    frames = payload.get("frames")
    if (
        payload.get("version") != 1
        or not isinstance(grids, dict)
        or not isinstance(frames, list)
        or not frames
    ):
        raise UpdateFailed("Időkép radar index has an unsupported structure")

    processed_grids: dict[str, dict[str, Any]] = {}
    for grid_name in ("ce", "eu"):
        grid = grids.get(grid_name)
        if (
            not isinstance(grid, dict)
            or not isinstance(grid.get("coordinates"), list)
            or not isinstance(grid.get("width"), int)
            or not isinstance(grid.get("height"), int)
        ):
            raise UpdateFailed(f"Időkép radar index has an invalid {grid_name} grid")
        processed_grids[grid_name] = {
            "coordinates": grid["coordinates"],
            "width": grid["width"],
            "height": grid["height"],
        }

    def process_frame(frame: Any) -> dict[str, Any] | None:
        if not isinstance(frame, dict) or not isinstance(frame.get("time"), str):
            return None
        processed: dict[str, Any] = {"time": frame["time"]}
        for grid_name in ("ce", "eu"):
            asset = _proxy_url(frame.get(grid_name))
            if asset is not None:
                processed[grid_name] = asset
        tiles = frame.get("tiles")
        if isinstance(tiles, dict):
            processed_tiles = {
                name: asset
                for name in ("ce", "eu")
                if (asset := _proxy_url(tiles.get(name))) is not None
            }
            if processed_tiles:
                processed["tiles"] = processed_tiles
        for name in ("opera", "hu", "opera_fallback"):
            value = frame.get(name)
            if isinstance(value, (str, bool, list)):
                processed[name] = value
        return processed if "ce" in processed or "eu" in processed else None

    processed_frames = [
        item for frame in frames[:120] if (item := process_frame(frame)) is not None
    ]
    processed_forecast = (
        [
            item
            for frame in payload.get("forecast", [])[:48]
            if (item := process_frame(frame)) is not None
        ]
        if isinstance(payload.get("forecast", []), list)
        else []
    )
    if not processed_frames:
        raise UpdateFailed("Időkép radar index contains no usable frames")

    coverage = payload.get("coverage")
    processed_coverage = (
        {
            name: asset
            for name in ("ce", "eu")
            if (asset := _proxy_url(coverage.get(name))) is not None
        }
        if isinstance(coverage, dict)
        else {}
    )

    tiles = payload.get("tiles")
    processed_tile_info: dict[str, Any] = {}
    if isinstance(tiles, dict):
        for grid_name in ("ce", "eu"):
            metadata = tiles.get(grid_name)
            if isinstance(metadata, dict):
                processed_tile_info[grid_name] = {
                    key: metadata[key]
                    for key in ("minzoom", "maxzoom", "bounds")
                    if key in metadata
                }
        tile_coverage = tiles.get("coverage")
        if isinstance(tile_coverage, dict):
            processed_tile_info["coverage"] = {
                name: asset
                for name in ("ce", "eu")
                if (asset := _proxy_url(tile_coverage.get(name))) is not None
            }
        tile_size = tiles.get("tile_size")
        if isinstance(tile_size, int):
            processed_tile_info["tile_size"] = tile_size

    return {
        "version": 1,
        "generated": payload.get("generated"),
        "step_minutes": payload.get("step_minutes", 5),
        "grids": processed_grids,
        "coverage": processed_coverage,
        "frames": processed_frames,
        "forecast": processed_forecast,
        "tiles": processed_tile_info,
        "attribution": payload.get("attribution"),
    }


class RadarDataCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch and normalize the public Időkép radar frame index."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the shared radar coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} radar",
            update_interval=RADAR_UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch, validate and normalize the radar index."""
        try:
            async with async_get_clientsession(self.hass).get(
                RADAR_INDEX_URL, timeout=RADAR_REQUEST_TIMEOUT
            ) as response:
                response.raise_for_status()
                if (
                    response.content_length is not None
                    and response.content_length > MAX_RADAR_INDEX_BYTES
                ):
                    raise UpdateFailed("Időkép radar index is too large")
                body = await _read_limited_response(response, MAX_RADAR_INDEX_BYTES)
                if body is None:
                    raise UpdateFailed("Időkép radar index is too large")
                payload = json.loads(body)
        except UpdateFailed:
            raise
        except (aiohttp.ClientError, TimeoutError, TypeError, ValueError) as err:
            raise UpdateFailed(f"Error fetching Időkép radar index: {err}") from err
        return _process_radar_index(payload)


class RadarIndexView(HomeAssistantView):
    """Expose the cached radar index to the authenticated Lovelace frontend."""

    url = RADAR_API_PATH
    name = f"api:{DOMAIN}:radar"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        """Return the latest normalized radar index."""
        coordinator: RadarDataCoordinator | None = getattr(
            request.app["hass"].data.get(DATA_RADAR),
            "coordinator",
            None,
        )
        if coordinator is None or coordinator.data is None:
            return self.json({"error": "Radar data is not available yet"}, 503)
        return self.json(coordinator.data)


class RadarCardResourceView(HomeAssistantView):
    """Serve the integration's custom Lovelace card JavaScript."""

    url = RADAR_CARD_RESOURCE_PATH
    name = f"api:{DOMAIN}:radar-card"
    requires_auth = False

    async def get(self, request: web.Request) -> web.FileResponse:
        """Return the standalone custom card module."""
        card_path = Path(__file__).parent / "www" / "idokep-radar-card.js"
        if not card_path.is_file():
            _LOGGER.error("Időkép radar card resource is missing: %s", card_path)
            raise web.HTTPNotFound()
        return web.FileResponse(
            card_path,
            headers={
                "Cache-Control": "no-cache",
                "Content-Type": "text/javascript; charset=utf-8",
            },
        )


class RadarTileView(HomeAssistantView):
    """Proxy static radar image assets through Home Assistant."""

    url = RADAR_TILE_API_PATH
    name = f"api:{DOMAIN}:radar:tile"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        """Fetch a validated radar image or country-mask asset from Időkép."""
        path = request.query.get("path")
        if not _is_radar_asset_path(path):
            return self.json({"error": "Invalid radar asset path"}, 400)

        try:
            async with async_get_clientsession(request.app["hass"]).get(
                f"{RADAR_BASE_URL}{path}", timeout=RADAR_REQUEST_TIMEOUT
            ) as response:
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
                allowed_content_types = (
                    (
                        "application/octet-stream",
                        "application/geo+json",
                        "application/json",
                    )
                    if path == RADAR_COUNTRY_MASK_PATH
                    else ("image/png", "image/webp")
                )
                if content_type not in allowed_content_types:
                    return self.json({"error": "Unexpected radar asset type"}, 502)
                if (
                    response.content_length is not None
                    and response.content_length > MAX_RADAR_ASSET_BYTES
                ):
                    return self.json({"error": "Radar asset is too large"}, 502)
                body = await _read_limited_response(response, MAX_RADAR_ASSET_BYTES)
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("Unable to fetch Időkép radar asset %s: %s", path, err)
            return self.json({"error": "Unable to fetch radar asset"}, 502)

        if body is None:
            return self.json({"error": "Radar asset is too large"}, 502)
        return web.Response(
            body=body,
            content_type=content_type,
            headers={"Cache-Control": "public, max-age=300"},
        )
