"""Tests for the Időkép radar backend."""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace

import pytest
from aiohttp import web
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.idokep import radar
from custom_components.idokep.radar import (
    DATA_RADAR,
    MAX_RADAR_ASSET_BYTES,
    MAX_RADAR_INDEX_BYTES,
    RADAR_COUNTRY_MASK_PATH,
    RADAR_TILE_API_PATH,
    RadarCardResourceView,
    RadarDataCoordinator,
    RadarIndexView,
    RadarTileView,
    _classify_radar_pixel,
    _is_radar_asset_path,
    _process_radar_index,
)


class FakeResponseContent:
    """A small stream-reader stub for upstream response bodies."""

    def __init__(self, body: bytes) -> None:
        self._body = BytesIO(body)
        self.bytes_read = 0

    async def read(self, size: int) -> bytes:
        chunk = self._body.read(size)
        self.bytes_read += len(chunk)
        return chunk


@pytest.mark.parametrize(
    ("rgba", "expected"),
    [
        ((0, 0, 0, 0), "no_precipitation"),
        ((0, 255, 0, 255), "light"),
        ((255, 255, 0, 255), "moderate"),
        ((255, 0, 0, 255), "heavy"),
    ],
)
def test_classify_radar_pixel(rgba, expected) -> None:
    """Transparent and radar palette colors map to broad intensity categories."""
    assert _classify_radar_pixel(rgba) == expected


def test_process_radar_index_rewrites_assets_for_home_assistant(
    fake_idokep,
) -> None:
    """Image and tile URLs use the authenticated Home Assistant proxy."""
    data = _process_radar_index(fake_idokep.radar_api_response)

    frame = data["frames"][0]
    assert frame["ce"] == (f"{RADAR_TILE_API_PATH}?path=/radar/eu/ce_202611181350.png")
    assert frame["tiles"]["ce"] == (
        f"{RADAR_TILE_API_PATH}?path=/radar/eu/t2/202611181350/ce/{{z}}/{{x}}/{{y}}.webp"
    )
    assert data["forecast"][0]["time"] == "2026-11-18T13:55:00Z"
    assert data["coverage"]["eu"] == (
        f"{RADAR_TILE_API_PATH}?path=/radar/eu/coverage_eu.png"
    )
    assert data["tiles"]["ce"]["maxzoom"] == 7


def test_process_radar_index_rejects_invalid_structure() -> None:
    """An unusable upstream response becomes an explicit update failure."""
    with pytest.raises(UpdateFailed, match="unsupported structure"):
        _process_radar_index({"version": 2, "frames": []})


@pytest.mark.parametrize(
    "path",
    [
        "/radar/eu/ce_frame.png",
        "/radar/eu/tiles/{z}/{x}/{y}.webp",
        RADAR_COUNTRY_MASK_PATH,
    ],
)
def test_radar_asset_paths_allow_expected_static_assets(path: str) -> None:
    """The proxy permits radar images, tiles, and the Hungary boundary mask."""
    assert _is_radar_asset_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "https://example.com/image.png",
        "/radar/eu/../private.png",
        "/radar/eu/../../api/config",
        "/api/config",
        "/radar/eu/script.js",
    ],
)
def test_radar_asset_paths_reject_other_resources(path: str) -> None:
    """The proxy cannot be used to fetch arbitrary URLs or non-image content."""
    assert not _is_radar_asset_path(path)


async def test_radar_coordinator_fetches_and_normalizes_index(
    hass, fake_idokep
) -> None:
    """The coordinator fetches the processed index and latest raster."""
    coordinator = RadarDataCoordinator(hass)
    await coordinator.async_refresh()

    assert coordinator.data is not None
    assert coordinator.data["generated"] == "2026-11-18T13:55:00Z"
    assert set(fake_idokep.requested) == {
        "https://www.idokep.hu/radar/eu/frames.json",
        "https://www.idokep.hu/radar/eu/ce_202611181350.png",
        "https://www.idokep.hu/radar/eu/fc_ce_202611181350_06.png",
        "https://www.idokep.hu/radar/eu/fc_ce_202611181350_12.png",
    }
    assert coordinator.radar_frame_time == "2026-11-18T13:50:00Z"
    assert coordinator.intensity_at(47.3773, 18.9215) == ("light", "#00FF00")
    assert coordinator.forecast_intensity_at(30, 47.3773, 18.9215) == (
        "moderate",
        "#FFFF00",
    )
    assert coordinator.forecast_intensity_at(60, 47.3773, 18.9215) == (
        "heavy",
        "#FF0000",
    )
    assert coordinator.radar_forecast_times == {
        30: "2026-11-18T14:20:00Z",
        60: "2026-11-18T14:50:00Z",
    }
    assert all(
        headers is not None
        and headers["User-Agent"].startswith("HomeAssistant-idokep/")
        for headers in fake_idokep.headers
    )


async def test_radar_coordinator_stops_reading_oversized_index(
    monkeypatch, hass
) -> None:
    """The radar JSON index is bounded even without a Content-Length header."""
    stream = FakeResponseContent(b"x" * (MAX_RADAR_INDEX_BYTES + 100))

    class OversizedResponse:
        content_length = None

        def __init__(self) -> None:
            self.content = stream

        def raise_for_status(self) -> None:
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> None:
            return None

    class IndexSession:
        def get(self, url: str, headers=None, timeout=None) -> OversizedResponse:
            assert url == radar.RADAR_INDEX_URL
            assert headers is not None
            assert headers["User-Agent"].startswith("HomeAssistant-idokep/")
            return OversizedResponse()

    monkeypatch.setattr(radar, "async_get_clientsession", lambda _: IndexSession())
    coordinator = RadarDataCoordinator(hass)

    with pytest.raises(UpdateFailed, match="index is too large"):
        await coordinator._async_update_data()

    assert stream.bytes_read == MAX_RADAR_INDEX_BYTES + 1


async def test_radar_index_view_returns_service_unavailable_without_data() -> None:
    """The API view reports its cache state explicitly before first refresh."""
    request = SimpleNamespace(app={"hass": SimpleNamespace(data={})})

    response = await RadarIndexView().get(request)

    assert response.status == 503


async def test_radar_index_view_returns_cached_coordinator_data(hass) -> None:
    """The authenticated API view reads the shared radar coordinator."""
    coordinator = RadarDataCoordinator(hass)
    coordinator.data = {"frames": [{"time": "2026-11-18T13:50:00Z"}]}
    request = SimpleNamespace(
        app={
            "hass": SimpleNamespace(
                data={DATA_RADAR: SimpleNamespace(coordinator=coordinator)}
            )
        }
    )

    response = await RadarIndexView().get(request)

    assert response.status == 200
    assert b"2026-11-18T13:50:00Z" in response.body


async def test_radar_card_resource_is_served() -> None:
    """The JavaScript card is available as a Lovelace resource."""
    response = await RadarCardResourceView().get(SimpleNamespace())

    assert response.status == 200
    assert response.content_type in ("text/javascript", "application/javascript")


async def test_radar_tile_view_proxies_image_from_fixed_upstream(monkeypatch) -> None:
    """The tile view returns image bytes and never accepts a caller host."""
    expected_url = "https://www.idokep.hu/radar/eu/frame.png"

    class ImageResponse:
        headers = {"Content-Type": "image/png"}
        content_length = 4

        def __init__(self) -> None:
            self.content = FakeResponseContent(b"PNG!")

        def raise_for_status(self) -> None:
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> None:
            return None

    class ImageSession:
        def get(self, url: str, headers=None, timeout=None) -> ImageResponse:
            assert url == expected_url
            assert headers == {"User-Agent": "test"}
            return ImageResponse()

    async def request_headers(_hass) -> dict[str, str]:
        return {"User-Agent": "test"}

    monkeypatch.setattr(radar, "async_get_clientsession", lambda hass: ImageSession())
    monkeypatch.setattr(radar, "async_request_headers", request_headers)
    request = SimpleNamespace(
        query={"path": "/radar/eu/frame.png"},
        app={"hass": object()},
    )

    response = await RadarTileView().get(request)

    assert isinstance(response, web.Response)
    assert response.status == 200
    assert response.content_type == "image/png"
    assert response.body == b"PNG!"


async def test_radar_tile_view_stops_reading_oversized_chunked_response(
    monkeypatch,
) -> None:
    """An oversized response without Content-Length is cut off at the limit."""
    stream = FakeResponseContent(b"x" * (MAX_RADAR_ASSET_BYTES + 100))

    class OversizedResponse:
        headers = {"Content-Type": "image/png"}
        content_length = None

        def __init__(self) -> None:
            self.content = stream

        def raise_for_status(self) -> None:
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> None:
            return None

    class ImageSession:
        def get(self, url: str, headers=None, timeout=None) -> OversizedResponse:
            assert headers == {"User-Agent": "test"}
            return OversizedResponse()

    async def request_headers(_hass) -> dict[str, str]:
        return {"User-Agent": "test"}

    monkeypatch.setattr(radar, "async_get_clientsession", lambda hass: ImageSession())
    monkeypatch.setattr(radar, "async_request_headers", request_headers)
    request = SimpleNamespace(
        query={"path": "/radar/eu/frame.png"},
        app={"hass": object()},
    )

    response = await RadarTileView().get(request)

    assert response.status == 502
    assert stream.bytes_read == MAX_RADAR_ASSET_BYTES + 1


async def test_radar_tile_view_proxies_country_mask(monkeypatch) -> None:
    """The fixed OpenStreetMap boundary asset is available as JSON."""
    expected_url = f"https://www.idokep.hu{RADAR_COUNTRY_MASK_PATH}"

    class MaskResponse:
        headers = {"Content-Type": "application/octet-stream"}
        content_length = 2

        def __init__(self) -> None:
            self.content = FakeResponseContent(b"{}")

        def raise_for_status(self) -> None:
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> None:
            return None

    class MaskSession:
        def get(self, url: str, headers=None, timeout=None) -> MaskResponse:
            assert url == expected_url
            assert headers == {"User-Agent": "test"}
            return MaskResponse()

    async def request_headers(_hass) -> dict[str, str]:
        return {"User-Agent": "test"}

    monkeypatch.setattr(radar, "async_get_clientsession", lambda hass: MaskSession())
    monkeypatch.setattr(radar, "async_request_headers", request_headers)
    request = SimpleNamespace(
        query={"path": RADAR_COUNTRY_MASK_PATH},
        app={"hass": object()},
    )

    response = await RadarTileView().get(request)

    assert response.status == 200
    assert response.content_type == "application/octet-stream"
    assert response.body == b"{}"
