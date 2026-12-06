"""Parser tests for the Időkép mobile API."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiohttp
import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.idokep import coordinator
from custom_components.idokep.binary_sensor import storm_expected
from custom_components.idokep.coordinator import (
    FetchWeatherData,
    map_condition,
)

from .conftest import FIXTURE_TIME, FakeClientSession

BUDAPEST = ZoneInfo("Europe/Budapest")
VALID_CONDITIONS = {
    "clear-night",
    "cloudy",
    "exceptional",
    "fog",
    "hail",
    "lightning",
    "lightning-rainy",
    "partlycloudy",
    "pouring",
    "rainy",
    "snowy",
    "snowy-rainy",
    "sunny",
    "windy",
    "windy-variant",
}


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"city": {"latitude": 47.3773, "longitude": 18.9215}}, (47.3773, 18.9215)),
        ({"city": {"latitude": 91, "longitude": 18}}, None),
        ({"city": {"latitude": "unknown", "longitude": 18}}, None),
        ({"city": {"latitude": True, "longitude": 18}}, None),
        ({"city": None}, None),
        ({"error": {"message": "Unknown city"}}, None),
    ],
)
def test_parse_api_location_coordinates(payload, expected) -> None:
    """Valid coordinates from the Időkép city API are accepted."""
    assert coordinator._parse_api_location_coordinates(payload) == expected


async def _fetch(session: FakeClientSession, local_tz=BUDAPEST) -> dict:
    return await FetchWeatherData(
        session, "Érd", local_tz, BUDAPEST, {"User-Agent": "test"}
    )


@pytest.fixture
async def weather(freezer):
    """Parse synthetic Érd API data at the fixed test time."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    data = await _fetch(session)
    data["session"] = session
    return data


async def test_requests_apis_with_headers(weather) -> None:
    """Current and forecast data come from two API requests."""
    session = weather["session"]
    assert session.requested == [
        "https://androidapi.idokep.hu/api/weather/%C3%89rd/",
        "https://androidapi.idokep.hu/api/current_weather/%C3%89rd/",
    ]
    assert session.headers == [{"User-Agent": "test"}] * 2


async def test_current_weather(weather) -> None:
    """Current temperature and mapped condition come from the mobile API."""
    assert weather["current"] == {
        "condition": "cloudy",
        "condition_hu": "erősen felhős",
        "native_temperature": 14,
        "native_temperature_unit": "°C",
        "short_forecast": "Synthetic forecast title",
        "sunrise": datetime(2026, 11, 18, 6, 54, tzinfo=BUDAPEST),
        "sunset": datetime(2026, 11, 18, 16, 5, tzinfo=BUDAPEST),
    }


async def test_short_forecast_missing_title(freezer) -> None:
    """Missing forecast titles do not produce a short forecast value."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.api_response["today"].pop("title")

    data = await _fetch(session)

    assert data["current"]["short_forecast"] is None


async def test_current_values_come_from_current_weather_api(freezer) -> None:
    """API temperature and sky code supply the current weather."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.current_api_response.update({"sky": "010", "temp": 9})

    data = await _fetch(session)

    assert data["current"]["native_temperature"] == 9
    assert data["current"]["condition"] == "sunny"
    assert data["current"]["condition_hu"] == "derült"


async def test_daily_forecast(weather) -> None:
    """API daily records become one forecast per day with real dates."""
    daily = weather["daily_forecast"]
    assert len(daily) == 15
    assert [d["datetime"][:10] for d in daily[:2]] == ["2026-11-18", "2026-11-19"]
    # The month changes inside the forecast; the API timestamp carries the date.
    assert daily[-1]["datetime"] == "2026-12-02T00:00:00+01:00"
    for day in daily:
        assert day["condition"] in VALID_CONDITIONS
        assert isinstance(day["temperature"], int)
        assert day["temperature"] >= day["templow"]


async def test_daily_precipitation_amounts(weather) -> None:
    """The API has no daily precipitation amount."""
    assert all("precipitation" not in day for day in weather["daily_forecast"])


async def test_hourly_forecast(weather) -> None:
    """Hourly cards have time zone aware times, wind and rain."""
    hourly = weather["hourly_forecast"]
    assert len(hourly) == 36
    times = [datetime.fromisoformat(hour["datetime"]) for hour in hourly]
    assert all(t.tzinfo is not None for t in times)
    assert times == sorted(times)
    assert times[0].hour == 14
    for hour in hourly:
        assert hour["condition"] in VALID_CONDITIONS
        assert isinstance(hour["temperature"], int)
        assert hour["wind_speed"] is not None
        assert 0 <= hour["wind_bearing"] <= 360
        assert isinstance(hour["precipitation_probability"], int)
    assert any(hour["precipitation"] > 0 for hour in hourly)


async def test_hourly_precipitation_in_tenths_of_mm(weather) -> None:
    """Hourly API rain amounts are retained in millimetres."""
    hourly = weather["hourly_forecast"]
    # 14:00-22:00 on 19 November.
    rainy = [hour["precipitation"] for hour in hourly[24:33]]
    assert rainy == [0.7, 1.2, 2.3, 3.4, 3.9, 3.2, 2.0, 0.9, 0.3]
    # The daily API records do not expose precipitation amounts.
    day = [h for h in hourly if h["datetime"].startswith("2026-11-19")]
    assert round(sum(h["precipitation"] for h in day), 1) == 17.9
    assert "precipitation" not in weather["daily_forecast"][1]


async def test_hourly_rain_chance_without_amount(weather) -> None:
    """Hours without an amount keep their chance of rain (issue #33)."""
    hourly = weather["hourly_forecast"]
    chances = {
        hour["datetime"]: hour["precipitation_probability"]
        for hour in hourly
        if hour["precipitation"] == 0
    }
    assert chances["2026-11-19T13:00:00+01:00"] == 0
    assert chances["2026-11-19T23:00:00+01:00"] == 25
    # Hours with no chance in the API stay at 0.
    assert chances["2026-11-18T14:00:00+01:00"] == 0


async def test_hourly_rain_placeholder_with_zero_probability(freezer) -> None:
    """The API's 1 mm placeholder is not precipitation when probability is zero."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    for hour in session.api_response["next_hours"]:
        hour["rain"] = "1"
        hour["rain_percentage"] = "0"

    data = await _fetch(session)

    assert {hour["precipitation"] for hour in data["hourly_forecast"]} == {0}


async def test_hourly_rain_amount_with_positive_probability_is_preserved(
    freezer,
) -> None:
    """A real hourly amount is retained when the API forecasts rain."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.api_response["next_hours"][0].update({"rain": "1", "rain_percentage": "30"})

    data = await _fetch(session)

    assert data["hourly_forecast"][0]["precipitation"] == 1


async def test_hourly_times_follow_local_time_zone(freezer) -> None:
    """Forecast times are converted to the Home Assistant time zone."""
    freezer.move_to(FIXTURE_TIME)
    data = await _fetch(FakeClientSession(), local_tz=ZoneInfo("UTC"))
    assert data["hourly_forecast"][0]["datetime"] == "2026-11-18T13:00:00+00:00"


async def test_missing_api_sun_times_are_none(freezer) -> None:
    """Absent API sunrise/sunset values remain unavailable."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.api_response["next_days"][0]["sunrise"] = None
    session.api_response["next_days"][0]["sunset"] = None

    data = await _fetch(session)

    assert data["current"]["sunrise"] is None
    assert data["current"]["sunset"] is None


async def test_api_without_forecast_data_fails(freezer) -> None:
    """A response without forecast lists is an update error."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.api_response = {}
    with pytest.raises(UpdateFailed):
        await _fetch(session)


def test_unknown_condition_is_none_and_logged_once(caplog, monkeypatch) -> None:
    """Unknown texts give no condition, and are logged once."""
    monkeypatch.setattr(coordinator, "_unknown_conditions", set())
    with caplog.at_level(logging.WARNING):
        assert map_condition("Teljesen új állapot") is None
        assert map_condition("teljesen  új állapot ") is None
    assert caplog.text.count("Unknown idokep.hu weather condition") == 1


@pytest.mark.parametrize(
    ("sky", "expected_title", "expected_condition"),
    [
        ("023", "erősen felhős", "cloudy"),
        ("921", "felhős", "cloudy"),
        ("934", "borult", "cloudy"),
        ("944", "eső", "rainy"),
        ("955", "havas-eső", "snowy-rainy"),
        ("966", "hó", "snowy"),
    ],
)
def test_current_condition_uses_mapping_then_tens_digit_fallback(
    sky, expected_title, expected_condition, caplog, monkeypatch
) -> None:
    """Unknown codes log and fall back to their tens digit."""
    monkeypatch.setattr(coordinator, "_missing_sky_mappings", set())
    with caplog.at_level(logging.WARNING):
        title, condition = coordinator._current_condition_from_sky(sky)
    assert title == expected_title
    assert condition == expected_condition
    if sky == "023":
        assert "Missing Időkép sky mapping" not in caplog.text
    else:
        assert "Missing Időkép sky mapping" in caplog.text
        assert "github.com/rinyakok/homeassistant_idokep/issues" in caplog.text


@pytest.mark.parametrize(
    ("sky", "expected_title", "expected_condition"),
    [
        ("000", "nincs adat", None),
        ("041", "szitálás", "rainy"),
        ("064", "hófúvás havazással", "snowy"),
        ("090", "zivatar", "lightning-rainy"),
        ("310", "derült", "sunny"),
        ("095", "hózivatar", "snowy"),
        ("099", "jégeső zivatarban", "lightning-rainy"),
        ("401", "párás, szeles idő", "fog"),
    ],
)
def test_current_condition_uses_added_icon_mappings(
    sky, expected_title, expected_condition, caplog, monkeypatch
) -> None:
    """New icon mappings resolve without unknown-code or unknown-title logs."""
    monkeypatch.setattr(coordinator, "_missing_sky_mappings", set())
    monkeypatch.setattr(coordinator, "_unknown_conditions", set())
    with caplog.at_level(logging.WARNING):
        title, condition = coordinator._current_condition_from_sky(sky)
    assert title == expected_title
    assert condition == expected_condition
    assert "Missing Időkép sky mapping" not in caplog.text
    assert "Unknown idokep.hu weather condition" not in caplog.text


async def test_current_api_error_response_fails(freezer) -> None:
    """A 200 response with an API error object is still a failed update."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.current_api_response = {"error": {"message": "Nincs ilyen város!"}}
    with pytest.raises(UpdateFailed, match="Nincs ilyen város"):
        await _fetch(session)


async def test_forecast_sky_title_mismatch_is_logged(freezer, caplog, monkeypatch):
    """Unknown API code/title pairs are logged while forecasts are retained."""
    freezer.move_to(FIXTURE_TIME)
    monkeypatch.setattr(coordinator, "_missing_sky_mappings", set())
    session = FakeClientSession()
    session.api_response["next_hours"][0]["sky"] = "999"
    with caplog.at_level(logging.WARNING):
        data = await _fetch(session)
    assert data["hourly_forecast"]
    assert "Missing Időkép sky mapping for sky='999'" in caplog.text
    assert "github.com/rinyakok/homeassistant_idokep/issues" in caplog.text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Erősen felhős\n  ", "cloudy"),
        ("ködös", "fog"),
        ("ködszitálás", "fog"),
        ("porvihar", "exceptional"),
        ("", None),
        (None, None),
    ],
)
def test_map_condition(text, expected) -> None:
    """Texts are cleaned before mapping; new texts are mapped."""
    assert map_condition(text) == expected


async def test_forecast_api_returns_canonical_place_name(weather) -> None:
    """The canonical place name comes from the forecast API."""
    assert weather["location"] == "Érd"


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"today": {"city": "Érd"}}, "Érd"),
        ({"today": {"city": "Budapest XI. kerület"}}, "Budapest XI. kerület"),
        ({"today": {"city": "  Érd  "}}, "Érd"),
        ({"today": {"city": " "}}, None),
        ({"today": {}}, None),
        ({}, None),
    ],
)
def test_parse_api_location(payload, expected) -> None:
    """The city is taken from today.city in the forecast API response."""
    assert coordinator._parse_api_location(payload) == expected


def _hour(start: str, condition: str) -> dict:
    return {"datetime": start, "condition": condition}


@pytest.mark.parametrize(
    ("forecast", "expected"),
    [
        # A storm in the current hour (started 30 minutes ago).
        ([_hour("2026-11-18T13:00:00+01:00", "lightning-rainy")], True),
        # A storm starting in 45 minutes.
        ([_hour("2026-11-18T14:15:00+01:00", "lightning")], True),
        # A storm in two hours is not "next hour".
        ([_hour("2026-11-18T15:30:00+01:00", "lightning")], False),
        # A storm that ended.
        ([_hour("2026-11-18T12:00:00+01:00", "lightning")], False),
        # Rain is not a storm.
        ([_hour("2026-11-18T14:00:00+01:00", "rainy")], False),
        # Broken entries are ignored.
        ([{"condition": "lightning"}, _hour("x", "lightning")], False),
    ],
)
def test_storm_expected(forecast, expected) -> None:
    """Thunderstorm within the next hour (the HA conditions, not the text)."""
    now = datetime(2026, 11, 18, 13, 30, tzinfo=BUDAPEST)
    assert storm_expected(forecast, now, timedelta(hours=1)) is expected


async def test_daily_hazard_notes(weather) -> None:
    """Daily warning notes come from the API warning fields."""
    hazards = weather["hazards"]
    assert [(h["date"], h["description"]) for h in hazards] == [
        ("2026-11-18", "Hidegfront erős széllel"),
        ("2026-11-19", "Sok eső"),
        ("2026-11-20", "Szeles nap"),
        ("2026-11-21", "Hidegfront erős széllel"),
        ("2026-11-23", "Hidegfront erős széllel"),
    ]
    assert hazards[1]["icon_url"] == (
        "https://androidapi.idokep.hu/assets/alertIcons/nagymennyisegu_eso.png"
    )


async def test_no_alerts_on_a_calm_day(weather) -> None:
    """Level-zero API entries become explicit no-alert records."""
    assert set(weather["alerts"]) == set(coordinator.API_ALERT_TYPES)
    assert all(
        alert["severity"] == "none"
        and alert["now_level"] == 0
        and alert["today_level"] == 0
        for alert in weather["alerts"].values()
    )


async def test_api_alerts_keep_levels_separate_by_type(freezer) -> None:
    """Alerts retain both period levels and distinguish similar alert types."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.current_api_response["alert"] = {
        "now": [
            {"type": "szel", "level": 1},
            {"type": "zivatar", "level": 2},
            {"type": "eso", "level": 0},
            {"type": "hofuvas", "level": 2},
        ],
        "today": [
            {"type": "szel", "level": 1},
            {"type": "zivatar", "level": 3},
            {"type": "ho", "level": 3},
        ],
    }

    data = await _fetch(session)

    assert data["alerts"]["szel"] == {
        "type": "wind",
        "description": "Szél",
        "level": 1,
        "severity": "yellow",
        "now_level": 1,
        "today_level": 1,
        "periods": ["now", "today"],
    }
    assert data["alerts"]["zivatar"] == {
        "type": "thunderstorm",
        "description": "Zivatar",
        "level": 3,
        "severity": "red",
        "now_level": 2,
        "today_level": 3,
        "periods": ["now", "today"],
    }
    assert data["alerts"]["hofuvas"]["severity"] == "orange"
    assert data["alerts"]["hofuvas"]["now_level"] == 2
    assert data["alerts"]["ho"]["severity"] == "red"
    assert data["alerts"]["ho"]["today_level"] == 3
    assert data["alerts"]["eso"]["severity"] == "none"


async def test_unknown_api_alert_type_is_retained(freezer) -> None:
    """Unknown alert types keep their code and both severity periods."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    session.current_api_response["alert"] = {
        "now": [{"type": "ismeretlen", "level": 1}],
        "today": [{"type": "ismeretlen", "level": 3}],
    }

    data = await _fetch(session)

    assert data["alerts"]["ismeretlen"] == {
        "type": "general",
        "description": "ismeretlen",
        "level": 3,
        "severity": "red",
        "now_level": 1,
        "today_level": 3,
        "periods": ["now", "today"],
    }


@pytest.mark.parametrize(
    "alert_data",
    [None, {"today": []}, {"now": [], "today": None}],
)
async def test_invalid_alert_data_does_not_fail_weather_update(
    freezer, alert_data
) -> None:
    """Malformed alert data leaves weather usable and alerts explicitly unknown."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()
    if alert_data is None:
        session.current_api_response.pop("alert")
    else:
        session.current_api_response["alert"] = alert_data

    data = await _fetch(session)

    assert data["alerts"] is None
    assert data["current"]["native_temperature"] == 14
    assert data["hourly_forecast"]
    assert data["daily_forecast"]


async def test_21_day_forecast(freezer) -> None:
    """The API provides up to 21 days of daily forecast."""
    freezer.move_to(FIXTURE_TIME)
    session = FakeClientSession()

    data = await FetchWeatherData(session, "Érd", BUDAPEST, BUDAPEST, None, 21)

    daily = data["daily_forecast"]
    assert len(daily) == 21
    assert daily[0]["datetime"] == "2026-11-18T00:00:00+01:00"
    assert daily[-1]["datetime"] == "2026-12-08T00:00:00+01:00"
    # min and max close together ("min-max-close"): still max, then min.
    assert (daily[8]["temperature"], daily[8]["templow"]) == (3, 1)
    assert session.requested == [
        "https://androidapi.idokep.hu/api/weather/%C3%89rd/",
        "https://androidapi.idokep.hu/api/current_weather/%C3%89rd/",
    ]


async def test_15_day_option_limits_api_forecast(weather) -> None:
    """The default limits the 21-day API response to 15 days."""
    assert len(weather["daily_forecast"]) == 15
