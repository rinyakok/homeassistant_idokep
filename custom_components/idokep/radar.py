"""Backend support for the Időkép radar Lovelace card."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from colorsys import rgb_to_hsv
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import quote

import aiohttp
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from PIL import Image

from .const import DOMAIN
from .coordinator import async_request_headers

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
RADAR_INTENSITY_OPTIONS = (
    "no_precipitation",
    "light",
    "moderate",
    "heavy",
)
RADAR_FORECAST_MINUTES = (30, 60)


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


def _classify_radar_pixel(rgba: tuple[int, int, int, int]) -> str:
    """Map a radar palette pixel to a broad, non-quantitative intensity."""
    red, green, blue, alpha = rgba
    if alpha < 16 or max(red, green, blue) < 8:
        return "no_precipitation"
    hue, _, _ = rgb_to_hsv(red / 255, green / 255, blue / 255)
    if hue < 0.055 or hue >= 0.78:
        return "heavy"
    if hue < 0.20:
        return "moderate"
    return "light"


def _parse_radar_time(value: Any) -> datetime | None:
    """Parse an aware timestamp from the Időkép radar index."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _forecast_frames(payload: dict[str, Any]) -> dict[int, dict[str, str]]:
    """Select forecast rasters 30 and 60 minutes after the latest radar frame."""
    frames = payload.get("frames")
    forecast = payload.get("forecast")
    if not isinstance(frames, list) or not isinstance(forecast, list):
        return {}

    frame_times = [
        _parse_radar_time(frame.get("time"))
        for frame in frames[:120]
        if isinstance(frame, dict)
        and isinstance(frame.get("ce"), str)
        and frame["ce"].endswith(".png")
        and _is_radar_asset_path(frame["ce"])
    ]
    base_time = max((value for value in frame_times if value is not None), default=None)
    if base_time is None:
        return {}

    selected: dict[int, dict[str, str]] = {}
    for offset in RADAR_FORECAST_MINUTES:
        target_time = base_time + timedelta(minutes=offset)
        for frame in forecast[:48]:
            if (
                isinstance(frame, dict)
                and _parse_radar_time(frame.get("time")) == target_time
                and isinstance(frame.get("ce"), str)
                and frame["ce"].endswith(".png")
                and _is_radar_asset_path(frame["ce"])
            ):
                selected[offset] = {"time": frame["time"], "ce": frame["ce"]}
                break
    return selected


def _decode_radar_image(body: bytes, width: int, height: int) -> Image.Image:
    """Decode and validate a radar PNG outside the event loop."""
    with Image.open(BytesIO(body)) as image:
        if image.format != "PNG" or image.size != (width, height):
            raise ValueError("Radar frame dimensions do not match its grid")
        image.load()
        return image.convert("RGBA")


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
        self._radar_image: Image.Image | None = None
        self._forecast_images: dict[int, Image.Image] = {}
        self.request_headers: dict[str, str] | None = None
        self.radar_forecast_times: dict[int, str] = {}
        self.radar_frame_time: str | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} radar",
            update_interval=RADAR_UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch, validate and normalize the radar index."""
        if self.request_headers is None:
            self.request_headers = await async_request_headers(self.hass)
        try:
            async with async_get_clientsession(self.hass).get(
                RADAR_INDEX_URL,
                headers=self.request_headers,
                timeout=RADAR_REQUEST_TIMEOUT,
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
        processed = _process_radar_index(payload)
        self._radar_image = None
        self._forecast_images = {}
        self.radar_forecast_times = {}
        self.radar_frame_time = None
        try:
            await self._load_latest_radar_image(payload)
        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ) as err:
            _LOGGER.warning("Unable to read latest Időkép radar image: %s", err)
        try:
            await self._load_radar_forecast_images(payload)
        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ) as err:
            _LOGGER.warning("Unable to read Időkép radar forecast images: %s", err)
        return processed

    async def _load_latest_radar_image(self, payload: dict[str, Any]) -> None:
        """Load the latest central-Europe raster used for location readings."""
        frames = payload.get("frames")
        grid = payload.get("grids", {}).get("ce")
        if not isinstance(frames, list) or not isinstance(grid, dict):
            return
        width, height = self._validated_grid_dimensions(grid)

        frame = next(
            (
                item
                for item in reversed(frames)
                if isinstance(item, dict)
                and isinstance(item.get("time"), str)
                and isinstance(item.get("ce"), str)
                and item["ce"].endswith(".png")
                and _is_radar_asset_path(item["ce"])
            ),
            None,
        )
        if frame is None:
            _LOGGER.debug("The Időkép radar index has no central-Europe PNG frame")
            return

        self._radar_image = await self._async_fetch_radar_image(
            frame["ce"], width, height
        )
        self.radar_frame_time = frame["time"]

    async def _load_radar_forecast_images(self, payload: dict[str, Any]) -> None:
        """Load forecast rasters used by the location forecast sensors."""
        selected = _forecast_frames(payload)
        if not selected:
            return
        grid = payload.get("grids", {}).get("ce")
        if not isinstance(grid, dict):
            return
        width, height = self._validated_grid_dimensions(grid)

        async def load_forecast(offset: int, frame: dict[str, str]) -> None:
            try:
                image = await self._async_fetch_radar_image(frame["ce"], width, height)
            except (
                aiohttp.ClientError,
                TimeoutError,
                OSError,
                ValueError,
                Image.DecompressionBombError,
            ) as err:
                _LOGGER.warning(
                    "Unable to read %s-minute Időkép radar forecast: %s", offset, err
                )
                return
            self._forecast_images[offset] = image
            self.radar_forecast_times[offset] = frame["time"]

        await asyncio.gather(
            *(load_forecast(offset, frame) for offset, frame in selected.items())
        )

    @staticmethod
    def _validated_grid_dimensions(grid: dict[str, Any]) -> tuple[int, int]:
        """Validate image dimensions before decoding a radar raster."""
        width = grid.get("width")
        height = grid.get("height")
        if (
            not isinstance(width, int)
            or isinstance(width, bool)
            or not isinstance(height, int)
            or isinstance(height, bool)
            or width <= 0
            or height <= 0
            or width * height > 10_000_000
        ):
            raise ValueError("Radar grid dimensions are invalid")
        return width, height

    async def _async_fetch_radar_image(
        self, path: str, width: int, height: int
    ) -> Image.Image:
        """Fetch, validate and decode one central-Europe PNG raster."""
        session = async_get_clientsession(self.hass)
        async with session.get(
            f"{RADAR_BASE_URL}{path}",
            headers=self.request_headers,
            timeout=RADAR_REQUEST_TIMEOUT,
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
            if content_type != "image/png":
                raise ValueError("Radar frame is not a PNG image")
            if (
                response.content_length is not None
                and response.content_length > MAX_RADAR_ASSET_BYTES
            ):
                raise ValueError("Radar frame is too large")
            body = await _read_limited_response(response, MAX_RADAR_ASSET_BYTES)
        if body is None:
            raise ValueError("Radar frame is too large")

        return await self.hass.async_add_executor_job(
            _decode_radar_image, body, width, height
        )

    def intensity_at(
        self, latitude: float, longitude: float
    ) -> tuple[str, str | None] | None:
        """Return the classified radar pixel and its color at a location."""
        return self._intensity_at_image(self._radar_image, latitude, longitude)

    def forecast_intensity_at(
        self, offset_minutes: int, latitude: float, longitude: float
    ) -> tuple[str, str | None] | None:
        """Return the forecast radar pixel and its color at a location."""
        return self._intensity_at_image(
            self._forecast_images.get(offset_minutes), latitude, longitude
        )

    def _intensity_at_image(
        self, image: Image.Image | None, latitude: float, longitude: float
    ) -> tuple[str, str | None] | None:
        """Classify a grid pixel for the configured location."""
        if image is None or self.data is None:
            return None
        grid = self.data.get("grids", {}).get("ce")
        coordinates = grid.get("coordinates") if isinstance(grid, dict) else None
        if not isinstance(coordinates, list) or len(coordinates) < 3:
            return None
        try:
            west = coordinates[0][0]
            north = coordinates[0][1]
            east = coordinates[2][0]
            south = coordinates[2][1]
        except (IndexError, TypeError):
            return None
        if (
            not all(
                isinstance(value, (int, float)) for value in (west, south, east, north)
            )
            or not west <= longitude <= east
            or not south <= latitude <= north
            or east <= west
            or north <= south
        ):
            return None

        x = round((longitude - west) / (east - west) * (image.width - 1))
        y = round((north - latitude) / (north - south) * (image.height - 1))
        red, green, blue, alpha = image.getpixel((x, y))
        color = f"#{red:02X}{green:02X}{blue:02X}" if alpha >= 16 else None
        return _classify_radar_pixel((red, green, blue, alpha)), color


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
            request_headers = await async_request_headers(request.app["hass"])
            async with async_get_clientsession(request.app["hass"]).get(
                f"{RADAR_BASE_URL}{path}",
                headers=request_headers,
                timeout=RADAR_REQUEST_TIMEOUT,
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
