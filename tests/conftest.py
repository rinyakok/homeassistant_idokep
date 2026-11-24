"""Shared fixtures for the Időkép integration tests."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import unquote

import pytest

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
                    5: "Hidegfront erős széllel",
                }.get(index, ""),
                "warn_icon": (
                    "/assets/alertIcons/nagymennyisegu_eso.png"
                    if index == 1
                    else "/assets/alertIcons/szel.png"
                    if index in (0, 2, 5)
                    else ""
                ),
            }
        )
    return {
        "today": {"city": "Érd"},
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


class FakeResponse:
    """Minimal stand-in for an aiohttp response."""

    def __init__(self, text: str) -> None:
        self._text = text

    def raise_for_status(self) -> None:
        return None

    async def text(self) -> str:
        return self._text

    async def json(self) -> object:
        return json.loads(self._text)

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, *exc) -> None:
        return None


class FakeClientSession:
    """Serves synthetic API responses instead of live data."""

    def __init__(self) -> None:
        self.echo_location = True
        self.requested: list[str] = []
        self.headers: list[dict | None] = []
        self.error: Exception | None = None
        self.api_error: Exception | None = None
        self.current_api_error: Exception | None = None
        self.current_api_response = _current_weather_api_response()
        self.api_response = _weather_api_response()

    def get(self, url: str, headers=None, timeout=None) -> FakeResponse:
        self.requested.append(url)
        self.headers.append(headers)
        if self.error is not None:
            raise self.error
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


@pytest.fixture(autouse=True)
def enable_custom_integrations(enable_custom_integrations):
    """Allow Home Assistant to load this repository's integration."""
    return


@pytest.fixture
def fake_idokep(monkeypatch) -> FakeClientSession:
    """Answer Időkép API requests with synthetic responses."""
    session = FakeClientSession()
    for module in ("coordinator", "config_flow"):
        monkeypatch.setattr(
            f"custom_components.idokep.{module}.async_get_clientsession",
            lambda hass: session,
        )
    return session
