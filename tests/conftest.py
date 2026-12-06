"""Shared fixtures for the Időkép integration tests."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from io import BytesIO
from urllib.parse import unquote

import pytest
from PIL import Image

FIXTURE_TIME = "2026-11-18T13:58:00+01:00"


def _weather_api_response() -> dict:
    """Return synthetic forecast data in the Időkép mobile API format."""
    budapest_tz = timezone(timedelta(hours=1))
    start = datetime(2026, 11, 18, 14, tzinfo=budapest_tz)
    rain_amounts = {
        24: "0.7",
        25: "1.2",
        26: "2.3",
        27: "3.4",
        28: "3.9",
        29: "3.2",
        30: "2.0",
        31: "0.9",
        32: "0.3",
    }
    next_hours = [
        {
            "time": str(int((start + timedelta(hours=index)).timestamp())),
            "sky": "010" if index % 2 == 0 else "022",
            "sky_title": "derült" if index % 2 == 0 else "közepesen felhős",
            "temp": str(14 - index // 5),
            "wind_speed": "21",
            "wind_direction": "180",
            "rain": rain_amounts.get(index, "0"),
            "rain_percentage": (
                "30" if index in rain_amounts else "25" if index == 33 else "0"
            ),
        }
        for index in range(36)
    ]

    next_days = []
    for index in range(21):
        forecast_date = date(2026, 11, 18) + timedelta(days=index)
        noon = datetime.combine(forecast_date, time(12), tzinfo=budapest_tz)
        next_days.append(
            {
                "time": str(int(noon.timestamp())),
                "sky": "022",
                "sunrise": str(
                    int(
                        datetime.combine(
                            forecast_date, time(6, 54), tzinfo=budapest_tz
                        ).timestamp()
                    )
                ),
                "sunset": str(
                    int(
                        datetime.combine(
                            forecast_date, time(16, 5), tzinfo=budapest_tz
                        ).timestamp()
                    )
                ),
                "sky_title": "közepesen felhős",
                "temp_max": "3" if index == 8 else "20",
                "temp_min": "1" if index == 8 else "10",
                "warn_text": {
                    0: "Hidegfront erős széllel",
                    1: "Sok eső",
                    2: "Szeles nap",
                    3: "Hidegfront erős széllel",
                    5: "Hidegfront erős széllel",
                }.get(index, ""),
                "warn_icon": (
                    "/assets/alertIcons/nagymennyisegu_eso.png"
                    if index == 1
                    else "/assets/alertIcons/szel.png"
                    if index in (0, 2, 3, 5)
                    else ""
                ),
            }
        )
    return {
        "today": {"city": "Érd", "title": "Synthetic forecast title"},
        "next_hours": next_hours,
        "next_days": next_days,
    }


def _current_weather_api_response() -> dict:
    """Return a current API response without active alerts."""
    return {
        "sky": "023",
        "temp": 14,
        "alert": {
            "now": [
                {"type": alert_type, "level": 0}
                for alert_type in ("zivatar", "szel", "eso", "onoseso", "hofuvas")
            ],
            "today": [
                {"type": alert_type, "level": 0}
                for alert_type in (
                    "zivatar",
                    "szel",
                    "eso",
                    "onoseso",
                    "hofuvas",
                    "ho",
                    "kod",
                    "fagy",
                    "meleg",
                )
            ],
        },
    }


def _radar_api_response() -> dict:
    """Return a small radar index with observed and forecast frames."""
    ce_bounds = [[12.0, 51.0], [26.0, 51.0], [26.0, 43.0], [12.0, 43.0]]
    eu_bounds = [[-28.0, 73.0], [36.0, 73.0], [36.0, 34.0], [-28.0, 34.0]]
    return {
        "version": 1,
        "generated": "2026-11-18T13:55:00Z",
        "step_minutes": 5,
        "grids": {
            "ce": {"coordinates": ce_bounds, "width": 2140, "height": 1756},
            "eu": {"coordinates": eu_bounds, "width": 2375, "height": 2700},
        },
        "coverage": {
            "ce": "/radar/eu/coverage_ce.png",
            "eu": "/radar/eu/coverage_eu.png",
        },
        "frames": [
            {
                "time": "2026-11-18T13:50:00Z",
                "ce": "/radar/eu/ce_202611181350.png",
                "eu": "/radar/eu/eu_202611181350.png",
                "tiles": {
                    "ce": "/radar/eu/t2/202611181350/ce/{z}/{x}/{y}.webp",
                    "eu": "/radar/eu/t2/202611181350/eu/{z}/{x}/{y}.webp",
                },
                "opera": "obs",
                "hu": True,
            }
        ],
        "forecast": [
            {
                "time": "2026-11-18T13:55:00Z",
                "ce": "/radar/eu/fc_ce_202611181350_01.png",
                "eu": "/radar/eu/fc_eu_202611181350_01.png",
            },
            {
                "time": "2026-11-18T14:20:00Z",
                "ce": "/radar/eu/fc_ce_202611181350_06.png",
                "eu": "/radar/eu/fc_eu_202611181350_06.png",
            },
            {
                "time": "2026-11-18T14:50:00Z",
                "ce": "/radar/eu/fc_ce_202611181350_12.png",
                "eu": "/radar/eu/fc_eu_202611181350_12.png",
            },
        ],
        "tiles": {
            "tile_size": 512,
            "ce": {"minzoom": 4, "maxzoom": 7, "bounds": [12, 43, 26, 51]},
            "eu": {"minzoom": 3, "maxzoom": 4, "bounds": [-28, 34, 36, 73]},
            "coverage": {
                "ce": "/radar/eu/t2/cov/ce/{z}/{x}/{y}.webp",
                "eu": "/radar/eu/t2/cov/eu/{z}/{x}/{y}.webp",
            },
        },
        "attribution": "HungaroMet; EUMETNET OPERA (CC BY 4.0)",
    }


@lru_cache(maxsize=3)
def _radar_frame_image(
    color: tuple[int, int, int, int] = (0, 255, 0, 255),
) -> bytes:
    """Return a transparent synthetic radar image with one green echo."""
    bounds = (12.0, 43.0, 26.0, 51.0)
    width, height = 2140, 1756
    latitude, longitude = 47.3773, 18.9215
    x = round((longitude - bounds[0]) / (bounds[2] - bounds[0]) * (width - 1))
    y = round((bounds[3] - latitude) / (bounds[3] - bounds[1]) * (height - 1))
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.putpixel((x, y), color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class FakeResponse:
    """Minimal stand-in for an aiohttp response."""

    def __init__(self, text: str) -> None:
        self._text = text
        self._body = text.encode()
        self._read_position = 0
        self.content = self
        self.headers = {"Content-Type": "application/json"}

    @property
    def content_length(self) -> int:
        """Return the response body size as aiohttp would."""
        return len(self._body)

    def raise_for_status(self) -> None:
        return None

    async def read(self, size: int = -1) -> bytes:
        """Read response bytes as aiohttp's stream reader does."""
        if size < 0:
            size = len(self._body) - self._read_position
        chunk = self._body[self._read_position : self._read_position + size]
        self._read_position += len(chunk)
        return chunk

    async def text(self) -> str:
        return self._content.decode()

    async def read(self) -> bytes:
        return self._content

    async def json(self) -> object:
        return json.loads(self._text)

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, *exc) -> None:
        return None


class FakeImageResponse(FakeResponse):
    """Stand-in for a binary radar PNG response."""

    def __init__(self, body: bytes) -> None:
        super().__init__("")
        self._body = body
        self.headers = {"Content-Type": "image/png"}


class FakeClientSession:
    """Serves synthetic API responses instead of live data."""

    def __init__(self) -> None:
        self.echo_location = True
        self.requested: list[str] = []
        self.headers: list[dict | None] = []
        self.error: Exception | None = None
        self.api_error: Exception | None = None
        self.current_api_error: Exception | None = None
        self.city_api_error: Exception | None = None
        self.station_api_error: Exception | None = None
        self.post_bodies: list[dict | None] = []
        self.current_api_response = _current_weather_api_response()
        self.api_response = _weather_api_response()
        self.radar_api_response = _radar_api_response()
        self.radar_image = _radar_frame_image()
        forecast = self.radar_api_response["forecast"]
        self.radar_images = {
            self.radar_api_response["frames"][-1]["ce"]: self.radar_image,
            forecast[1]["ce"]: _radar_frame_image((255, 255, 0, 255)),
            forecast[2]["ce"]: _radar_frame_image((255, 0, 0, 255)),
        }
        self.station_api_response = {
            "helyseg": "Csesztreg",
            "fullnev": "vorylacu",
            "honlap": "",
            "id": "159260",
            "cam_jog": 1,
            "data": [
                {
                    "timestamp": 1795707025,
                    "hom": -0.14,
                    "p": 1011.79,
                    "szelirany": 269,
                    "szelero": 2.22222,
                    "szellokes": 4.44444,
                    "rh": 90.9,
                    "csap1": 0,
                    "csap24": 9,
                }
            ],
        }

    def get(self, url: str, headers=None, timeout=None) -> FakeResponse:
        self.requested.append(url)
        self.headers.append(headers)
        if self.error is not None:
            raise self.error
        if "/api/station_measurements/&user=" in url:
            if self.station_api_error is not None:
                raise self.station_api_error
            return FakeResponse(
                json.dumps(self.station_api_response, ensure_ascii=False)
            )
        if "/radar/eu/frames.json" in url:
            return FakeResponse(json.dumps(self.radar_api_response))
        for path, image in self.radar_images.items():
            if url == f"https://www.idokep.hu{path}":
                return FakeImageResponse(image)
        if "/api/current_weather/" in url:
            if self.current_api_error is not None:
                raise self.current_api_error
            return FakeResponse(
                json.dumps(self.current_api_response, ensure_ascii=False)
            )
        if "/api/weather/" in url:
            if self.api_error is not None:
                raise self.api_error
            payload = self.api_response
            if self.echo_location:
                today = payload.get("today")
                if isinstance(today, dict):
                    today["city"] = unquote(url.rsplit("/", 2)[-2])
            return FakeResponse(json.dumps(payload, ensure_ascii=False))
        raise AssertionError(f"Unexpected URL: {url}")

    def post(self, url: str, headers=None, timeout=None, **kwargs) -> FakeResponse:
        self.requested.append(url)
        self.headers.append(headers)
        request_body = kwargs.get("json")
        self.post_bodies.append(request_body)
        if self.error is not None:
            raise self.error
        if url.endswith("/api/station_measurements/"):
            if self.station_api_error is not None:
                raise self.station_api_error
            if not isinstance(request_body, dict) or set(request_body) != {
                "user",
                "fields",
            }:
                raise AssertionError("Station API request is missing its user fields")
            return FakeResponse(
                json.dumps(self.station_api_response, ensure_ascii=False)
            )
        if self.city_api_error is not None:
            raise self.city_api_error
        if url.endswith("/api/city/"):
            if not isinstance(request_body, dict) or not isinstance(
                request_body.get("city"), str
            ):
                raise AssertionError("City API request is missing its city field")
            location = request_body["city"]
            latitude, longitude = (
                (47.6875, 17.6504)
                if location.casefold() == "győr"
                else (47.3773, 18.9215)
            )
            return FakeResponse(
                json.dumps(
                    {"city": {"latitude": latitude, "longitude": longitude}},
                    ensure_ascii=False,
                )
            )
        raise AssertionError(f"Unexpected URL: {url}")


@pytest.fixture(autouse=True)
def enable_custom_integrations(enable_custom_integrations):
    """Allow Home Assistant to load this repository's integration."""
    return


@pytest.fixture
def fake_idokep(monkeypatch) -> FakeClientSession:
    """Answer Időkép API requests with synthetic responses."""
    session = FakeClientSession()
    for module in ("coordinator", "config_flow", "radar", "station"):
        monkeypatch.setattr(
            f"custom_components.idokep.{module}.async_get_clientsession",
            lambda hass: session,
        )
    return session
