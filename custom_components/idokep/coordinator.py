"""Weather data coordinator for the Idokep Weather service."""

from __future__ import annotations

import logging
import math
import re
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from typing import Any
from urllib.parse import quote

import aiohttp
from homeassistant.components.weather import (
    Forecast,
    WeatherEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfTemperature,
)
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_API_ALERTS,
    ATTR_API_CONDITION,
    ATTR_API_CONDITION_HU,
    ATTR_API_CURRENT,
    ATTR_API_DAILY_FORECAST,
    ATTR_API_HAZARDS,
    ATTR_API_HOURLY_FORECAST,
    ATTR_API_LOCATION,
    ATTR_API_LOCATION_COORDINATES,
    ATTR_API_NATIVE_TEMPERATURE,
    ATTR_API_NATIVE_TEMPERATURE_UNIT,
    ATTR_API_SHORT_FORECAST,
    ATTR_API_SUNRISE,
    ATTR_API_SUNSET,
    CONF_FORECAST_DAYS,
    CONF_LOCATION,
    CONF_LOCATION_COORDINATES,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_LOCATION,
    DOMAIN,
    IDOKEP_API_BASE_URL,
    USER_AGENT_TEMPLATE,
    entry_unique_id,
)

_LOGGER = logging.getLogger(__name__)

WEATHER_UPDATE_INTERVAL = timedelta(minutes=20)
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
BUDAPEST_TZ_NAME = "Europe/Budapest"
weather_conditions: dict[str, str | None] = {
    "napos": "sunny",
    "derült": "sunny",
    "borult": "cloudy",
    "felhős": "cloudy",
    "erősen felhős": "cloudy",
    "közepesen felhős": "partlycloudy",
    "gyengén felhős": "partlycloudy",
    "zivatar": "lightning-rainy",
    "zápor": "rainy",
    "szitálás": "rainy",
    "gyenge eső": "rainy",
    "eső": "rainy",
    "eső viharos széllel": "rainy",
    # The following conditions shall be tested/confirmed
    "köd": "fog",
    "ködös": "fog",
    "ködszitálás": "fog",
    "párás": "fog",
    "pára": "fog",
    "villámlás": "lightning",
    "erős eső": "pouring",
    "jégeső": "hail",
    "havazás": "snowy",
    "intenzív havazás": "snowy",
    "hószállingózás": "snowy",
    "hófúvás": "snowy",
    "hófúvás havazással": "snowy",
    "hózápor": "snowy",
    "havas eső": "snowy-rainy",
    "havas-eső": "snowy-rainy",
    "hó": "snowy",
    "fagyott eső": "snowy-rainy",
    "ónos eső": "snowy-rainy",
    "szeles": "windy",
    "száraz zivatar": "lightning",
    "porvihar": "exceptional",
    "hózivatar": "snowy",
    "jégeső zivatarban": "lightning-rainy",
    "párás, szeles idő": "fog",
    "nincs adat": None,
}

sky_title_mapping = {
    "010": "derült",
    "011": "pára",
    "021": "gyengén felhős",
    "022": "közepesen felhős",
    "023": "erősen felhős",
    "030": "borult",
    "042": "gyenge eső",
    "043": "eső",
    "051": "havas eső",
    "052": "ónos eső",
    "061": "hószállingózás",
    "062": "havazás",
    "063": "intenzív havazás",
    "081": "zápor",
    "083": "hózápor",
    "090": "zivatar",
    "092": "száraz zivatar",
    "100": "köd",
    "310": "derült",
    "311": "pára",
    "321": "gyengén felhős",
    "322": "közepesen felhős",
    "323": "erősen felhős",
    "330": "borult",
    "342": "gyenge eső",
    "343": "eső",
    "351": "havas eső",
    "352": "ónos eső",
    "361": "hószállingózás",
    "362": "havazás",
    "363": "intenzív havazás",
    "365": "hófúvás havazással",
    "381": "zápor",
    "383": "hózápor",
    "390": "zivatar",
    "392": "száraz zivatar",
    # The following mappings are guesses based on the available SVG icons.
    # Verify them against API responses before treating them as authoritative.
    "000": "nincs adat",
    "040": "ködszitálás",
    "041": "szitálás",
    "053": "fagyott eső",
    "064": "hófúvás havazással",
    "065": "hófúvás havazással",
    "088": "jégeső",
    "095": "hózivatar",
    "099": "jégeső zivatarban",
    "101": "párás, szeles idő",
    "340": "ködszitálás",
    "341": "szitálás",
    "353": "fagyott eső",
    "388": "jégeső",
    "395": "hózivatar",
    "399": "jégeső zivatarban",
    "400": "köd",
    "401": "párás, szeles idő",
}

wind_mapping = {
    "szélcsend": 0,  # 0-1 km/h
    "gyenge szellő": 4,  # fuvallat (2-6 km/h)
    "enyhe": 9,  # (7-11 km/h)
    "gyenge": 15,  # (12-19 km/h)
    "mersekelt": 25,  # (20-29 km/h)
    "elenk": 35,  # (30-39 km/h)
    "eros": 45,  # (40-49 km/h)
    "viharos": 55,  # (50-60 km/h)
    "élénk viharos szél": 66,  # (61-72 km/h)
    "heves vihar": 79,  # (73-85 km/h)
    "dühöngő vihar": 93,  # (86-100 km/h)
    "heves szélvész": 108,  # (101-115 km/h)
    "orkán": 118,  # (115-120 km/h)
}

# Unknown condition texts already logged, so each one is logged only once.
_unknown_conditions: set[str] = set()
_missing_sky_mappings: set[tuple[str | None, str | None]] = set()


def map_condition(text: str | None) -> str | None:
    """Map an idokep.hu condition text to a Home Assistant condition.

    Unknown texts return None (state "unknown") instead of an invalid
    condition, and are logged once so they can be added to the mapping.
    """
    if not text:
        return None
    key = " ".join(text.split()).lower()
    condition = weather_conditions.get(key)
    if key not in weather_conditions and key not in _unknown_conditions:
        _unknown_conditions.add(key)
        _LOGGER.warning(
            "Unknown idokep.hu weather condition %r, please report it so it can "
            "be mapped",
            key,
        )
    return condition


def _normalize_sky_code(value: Any) -> str | None:
    """Normalize a three-digit Időkép sky code without losing leading zeros."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and 0 <= value <= 999:
        value = f"{value:03d}"
    if isinstance(value, str) and re.fullmatch(r"\d{3}", value):
        return value
    return None


def _log_missing_sky_mapping(
    sky: Any, sky_title: Any = None
) -> tuple[str | None, str | None]:
    """Log an unmapped code/title pair once and return normalized values."""
    sky_code = _normalize_sky_code(sky)
    title = sky_title if isinstance(sky_title, str) else None
    key = (sky_code or (str(sky) if sky is not None else None), title)
    if key not in _missing_sky_mappings:
        _missing_sky_mappings.add(key)
        _LOGGER.warning(
            "Missing Időkép sky mapping for sky=%r, sky_title=%r. "
            "Please report this mapping at "
            "https://github.com/rinyakok/homeassistant_idokep/issues",
            sky,
            sky_title,
        )
    return sky_code, title


def _current_condition_from_sky(sky: Any) -> tuple[str | None, str | None]:
    """Resolve current API sky code to a Hungarian label and HA condition."""
    sky_code = _normalize_sky_code(sky)
    title = sky_title_mapping.get(sky_code) if sky_code is not None else None
    if title is None:
        sky_code, _ = _log_missing_sky_mapping(sky)
        if sky_code is None:
            return None, None
        title = {
            "1": "derült",
            "2": "felhős",
            "3": "borult",
            "4": "eső",
            "5": "havas-eső",
            "6": "hó",
        }.get(sky_code[1])
    return title, map_condition(title)


def _parse_api_location(payload: dict[str, Any]) -> str | None:
    """Return the canonical city name from the forecast API response."""
    today = payload.get("today")
    if not isinstance(today, dict):
        return None
    city = today.get("city")
    if not isinstance(city, str):
        return None
    return city.strip() or None


def _parse_stored_location_coordinates(value: Any) -> tuple[float, float] | None:
    """Validate coordinates returned by Időkép or loaded from a config entry."""
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    latitude, longitude = value
    if (
        isinstance(latitude, bool)
        or isinstance(longitude, bool)
        or not isinstance(latitude, (int, float))
        or not isinstance(longitude, (int, float))
    ):
        return None
    latitude, longitude = float(latitude), float(longitude)
    if (
        not math.isfinite(latitude)
        or not math.isfinite(longitude)
        or not -90 <= latitude <= 90
        or not -180 <= longitude <= 180
    ):
        return None
    return latitude, longitude


def _parse_api_location_coordinates(
    payload: dict[str, Any],
) -> tuple[float, float] | None:
    """Extract and validate coordinates from the Időkép city API response."""
    city = payload.get("city")
    if not isinstance(city, dict):
        return None
    return _parse_stored_location_coordinates(
        (city.get("latitude"), city.get("longitude"))
    )


async def async_fetch_location_coordinates(
    session: aiohttp.ClientSession,
    location: str,
    request_headers: dict | None,
) -> tuple[float, float] | None:
    """Fetch coordinates for an Időkép location from its city API."""
    url = f"{IDOKEP_API_BASE_URL}/city/"
    async with session.post(
        url,
        json={"city": location},
        headers=request_headers,
        timeout=REQUEST_TIMEOUT,
    ) as response:
        response.raise_for_status()
        payload = await response.json()
    if not isinstance(payload, dict):
        return None
    return _parse_api_location_coordinates(payload)


def _is_night(
    moment: datetime, sunrise: datetime | None, sunset: datetime | None
) -> bool:
    """Return True if the time of day is before sunrise or after sunset."""
    if sunrise is None or sunset is None:
        return False
    return moment.time() > sunset.time() or moment.time() < sunrise.time()


def _night_condition(
    condition: str | None,
    moment: datetime,
    sunrise: datetime | None,
    sunset: datetime | None,
) -> str | None:
    """Use clear-night instead of sunny at night."""
    if condition == "sunny" and _is_night(moment, sunrise, sunset):
        return "clear-night"
    return condition


def _parse_current(
    payload: dict[str, Any],
    short_forecast: str | None,
    now: datetime,
    sunrise: datetime | None,
    sunset: datetime | None,
) -> dict:
    """Build current weather from the API."""
    condition_hu, condition = _current_condition_from_sky(payload.get("sky"))
    condition = _night_condition(condition, now, sunrise, sunset)
    temperature = _parse_api_number(payload.get("temp"))
    if temperature is None:
        raise UpdateFailed("Időkép current weather API response has no valid temp")

    return {
        ATTR_API_CONDITION: condition,
        ATTR_API_CONDITION_HU: condition_hu,
        ATTR_API_NATIVE_TEMPERATURE: temperature,
        ATTR_API_NATIVE_TEMPERATURE_UNIT: UnitOfTemperature.CELSIUS,
        ATTR_API_SHORT_FORECAST: short_forecast,
        ATTR_API_SUNRISE: sunrise,
        ATTR_API_SUNSET: sunset,
    }


def _parse_api_timestamp(value: Any) -> datetime | None:
    """Parse an Időkép API Unix timestamp."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    try:
        return datetime.fromtimestamp(int(value), UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _parse_api_number(value: Any) -> int | float | None:
    """Parse a numeric API field, including decimal strings."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


API_ALERT_LEVELS = {0: "none", 1: "yellow", 2: "orange", 3: "red"}
API_ALERT_TYPES = {
    "zivatar": ("thunderstorm", "Zivatar"),
    "szel": ("wind", "Szél"),
    "eso": ("rain", "Eső"),
    "onoseso": ("freezing_rain", "Ónos eső"),
    "hofuvas": ("snowdrift", "Hófúvás"),
    "ho": ("snow", "Hó"),
    "kod": ("fog", "Köd"),
    "fagy": ("frost", "Fagy"),
    "meleg": ("heat", "Meleg"),
}
_unknown_api_alert_types: set[str] = set()


def _parse_api_precipitation(hour: dict[str, Any]) -> int | float | None:
    """Ignore the API's 1 mm placeholder when rain probability is zero."""
    amount = _parse_api_number(hour.get("rain"))
    probability = _parse_api_number(hour.get("rain_percentage"))
    if amount == 1 and probability == 0:
        return 0
    return amount


def _parse_api_alerts(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Convert current and today's API alerts to per-type severity records."""
    alert_data = payload.get("alert")
    if not isinstance(alert_data, dict):
        raise UpdateFailed("Időkép current weather API response is missing alerts")

    alerts_by_type = {
        type_code: {
            "type": alert_type,
            "description": description,
            "level": 0,
            "severity": "none",
            "now_level": 0,
            "today_level": 0,
            "periods": [],
        }
        for type_code, (alert_type, description) in API_ALERT_TYPES.items()
    }
    for period in ("now", "today"):
        entries = alert_data.get(period)
        if not isinstance(entries, list):
            raise UpdateFailed(
                f"Időkép current weather API alert.{period} is not a list"
            )
        for entry in entries:
            if not isinstance(entry, dict):
                _LOGGER.warning("Skipping malformed Időkép %s alert entry", period)
                continue
            alert_type_code = entry.get("type")
            raw_level = entry.get("level")
            if isinstance(raw_level, str) and raw_level.isdigit():
                raw_level = int(raw_level)
            if (
                not isinstance(alert_type_code, str)
                or not alert_type_code.strip()
                or isinstance(raw_level, bool)
                or not isinstance(raw_level, int)
            ):
                _LOGGER.warning(
                    "Skipping malformed Időkép %s alert: type=%r, level=%r",
                    period,
                    alert_type_code,
                    raw_level,
                )
                continue
            severity = API_ALERT_LEVELS.get(raw_level)
            if severity is None:
                _LOGGER.warning(
                    "Ignoring unsupported Időkép alert level %r for type %r",
                    raw_level,
                    alert_type_code,
                )
                continue

            type_code = alert_type_code.strip().lower()
            alert_type, description = API_ALERT_TYPES.get(
                type_code, ("general", alert_type_code.strip())
            )
            if (
                type_code not in API_ALERT_TYPES
                and type_code not in _unknown_api_alert_types
            ):
                _unknown_api_alert_types.add(type_code)
                _LOGGER.warning(
                    "Unknown Időkép alert type %r; please report it at "
                    "https://github.com/rinyakok/homeassistant_idokep/issues",
                    type_code,
                )

            alert = alerts_by_type.setdefault(
                type_code,
                {
                    "type": alert_type,
                    "description": description,
                    "level": 0,
                    "severity": "none",
                    "now_level": 0,
                    "today_level": 0,
                    "periods": [],
                },
            )
            alert[f"{period}_level"] = max(alert[f"{period}_level"], raw_level)
            alert["level"] = max(alert["now_level"], alert["today_level"])
            alert["severity"] = API_ALERT_LEVELS[alert["level"]]
            if raw_level > 0 and period not in alert["periods"]:
                alert["periods"].append(period)

    return alerts_by_type


def _parse_api_icon(value: Any) -> str | None:
    """Return an absolute icon URL from the API."""
    if not isinstance(value, str) or not value.strip():
        return None
    if value.startswith(("https://", "http://")):
        return value
    return f"https://androidapi.idokep.hu/{value.lstrip('/')}"


def _parse_api_forecasts(
    payload: dict[str, Any],
    forecast_days: int,
    budapest_tz: tzinfo,
    local_tz: tzinfo,
    today: date,
) -> tuple[
    list[Forecast],
    list[Forecast],
    list[dict[str, Any]],
    datetime | None,
    datetime | None,
]:
    """Convert mobile API hourly and daily records to Home Assistant forecasts."""
    hourly_data = payload.get("next_hours")
    daily_data = payload.get("next_days")
    if not isinstance(hourly_data, list) or not isinstance(daily_data, list):
        raise UpdateFailed("Időkép forecast API response is missing forecast lists")

    sun_times: dict[date, tuple[datetime | None, datetime | None]] = {}
    for day in daily_data:
        if not isinstance(day, dict):
            continue
        timestamp = _parse_api_timestamp(day.get("time"))
        if timestamp is None:
            continue
        forecast_date = timestamp.astimezone(budapest_tz).date()
        sunrise = _parse_api_timestamp(day.get("sunrise"))
        sunset = _parse_api_timestamp(day.get("sunset"))
        sun_times[forecast_date] = (
            sunrise.astimezone(budapest_tz) if sunrise else None,
            sunset.astimezone(budapest_tz) if sunset else None,
        )
    current_sunrise, current_sunset = sun_times.get(today, (None, None))

    daily: list[Forecast] = []
    hazards: list[dict[str, Any]] = []
    for day in daily_data[:forecast_days]:
        if not isinstance(day, dict):
            continue
        timestamp = _parse_api_timestamp(day.get("time"))
        if timestamp is None:
            _LOGGER.debug("Skipping Időkép daily API entry without a valid time")
            continue

        forecast_date = timestamp.astimezone(budapest_tz).date()
        forecast_time = datetime.combine(
            forecast_date, time.min, tzinfo=budapest_tz
        ).astimezone(local_tz)
        sky = day.get("sky")
        sky_title = day.get("sky_title")
        sky_code = _normalize_sky_code(sky)
        if sky_code is None or sky_title_mapping.get(sky_code) != sky_title:
            _log_missing_sky_mapping(sky, sky_title)
        condition = map_condition(sky_title if isinstance(sky_title, str) else None)
        temperature = _parse_api_number(day.get("temp_max"))
        templow = _parse_api_number(day.get("temp_min"))

        forecast: Forecast = {
            "datetime": forecast_time.isoformat(),
            "condition": condition,
        }
        if temperature is not None:
            forecast["temperature"] = temperature
        if templow is not None:
            forecast["templow"] = templow
        if condition is not None or temperature is not None or templow is not None:
            daily.append(forecast)

        description = day.get("warn_text")
        if isinstance(description, str) and description.strip():
            hazards.append(
                {
                    "date": forecast_date.isoformat(),
                    "description": description.strip(),
                    "icon_url": _parse_api_icon(day.get("warn_icon")),
                }
            )

    hourly: list[Forecast] = []
    for hour in hourly_data:
        if not isinstance(hour, dict):
            continue
        timestamp = _parse_api_timestamp(hour.get("time"))
        if timestamp is None:
            _LOGGER.debug("Skipping Időkép hourly API entry without a valid time")
            continue

        local_time = timestamp.astimezone(local_tz)
        budapest_time = timestamp.astimezone(budapest_tz)
        sunrise, sunset = sun_times.get(budapest_time.date(), (None, None))
        sky = hour.get("sky")
        sky_title = hour.get("sky_title")
        sky_code = _normalize_sky_code(sky)
        if sky_code is None or sky_title_mapping.get(sky_code) != sky_title:
            _log_missing_sky_mapping(sky, sky_title)
        condition = _night_condition(
            map_condition(sky_title if isinstance(sky_title, str) else None),
            budapest_time,
            sunrise,
            sunset,
        )
        forecast: Forecast = {
            "datetime": local_time.isoformat(),
            "condition": condition,
        }
        fields = (
            ("temperature", _parse_api_number(hour.get("temp"))),
            ("wind_speed", _parse_api_number(hour.get("wind_speed"))),
            ("wind_bearing", _parse_api_number(hour.get("wind_direction"))),
            ("precipitation", _parse_api_precipitation(hour)),
            (
                "precipitation_probability",
                _parse_api_number(hour.get("rain_percentage")),
            ),
        )
        for key, value in fields:
            if value is not None:
                forecast[key] = value
        if condition is not None or len(forecast) > 1:
            hourly.append(forecast)

    if not hourly and not daily:
        raise UpdateFailed("Időkép forecast API returned no usable forecasts")
    return hourly, daily, hazards, current_sunrise, current_sunset


async def _fetch_api_forecasts(
    session: aiohttp.ClientSession,
    location: str,
    request_headers: dict | None,
) -> dict[str, Any]:
    """Fetch the Időkép Android app's forecast API response."""
    url = f"{IDOKEP_API_BASE_URL}/weather/{quote(location, safe='')}/"
    try:
        async with session.get(
            url, headers=request_headers, timeout=REQUEST_TIMEOUT
        ) as response:
            response.raise_for_status()
            payload = await response.json()
    except (aiohttp.ClientError, TimeoutError, TypeError, ValueError) as err:
        raise UpdateFailed(f"Error fetching Időkép forecast API: {err}") from err
    if not isinstance(payload, dict):
        raise UpdateFailed("Időkép forecast API response is not a JSON object")
    error = payload.get("error")
    if isinstance(error, dict) and error.get("message"):
        raise UpdateFailed(f"Időkép forecast API error: {error['message']}")
    return payload


async def _fetch_api_current_weather(
    session: aiohttp.ClientSession,
    location: str,
    request_headers: dict | None,
) -> dict[str, Any]:
    """Fetch current weather from the Időkép Android app API."""
    url = f"{IDOKEP_API_BASE_URL}/current_weather/{quote(location, safe='')}/"
    try:
        async with session.get(
            url, headers=request_headers, timeout=REQUEST_TIMEOUT
        ) as response:
            response.raise_for_status()
            payload = await response.json()
    except (aiohttp.ClientError, TimeoutError, TypeError, ValueError) as err:
        raise UpdateFailed(f"Error fetching Időkép current weather API: {err}") from err
    if not isinstance(payload, dict):
        raise UpdateFailed("Időkép current weather API response is not a JSON object")
    error = payload.get("error")
    if isinstance(error, dict) and error.get("message"):
        raise UpdateFailed(f"Időkép current weather API error: {error['message']}")
    return payload


# ======================= Fetch Forecast data ============================
async def FetchWeatherData(
    session: aiohttp.ClientSession,
    location: str | None,
    local_tz: tzinfo,
    budapest_tz: tzinfo,
    request_headers: dict | None = None,
    forecast_days: int = DEFAULT_FORECAST_DAYS,
) -> dict:
    """Fetch current and forecast data from the Időkép mobile API."""
    if location is None:
        location = DEFAULT_LOCATION

    _LOGGER.debug("Fetching data for location: %s", location)
    now = datetime.now(budapest_tz)

    forecast_payload = await _fetch_api_forecasts(session, location, request_headers)
    resolved_location = _parse_api_location(forecast_payload)
    current_payload = await _fetch_api_current_weather(
        session, location, request_headers
    )
    hourly, daily, hazards, sunrise, sunset = _parse_api_forecasts(
        forecast_payload, forecast_days, budapest_tz, local_tz, now.date()
    )
    today = forecast_payload.get("today")
    short_forecast = today.get("title") if isinstance(today, dict) else None
    if isinstance(short_forecast, str):
        short_forecast = short_forecast.strip() or None
    else:
        short_forecast = None
    current = _parse_current(current_payload, short_forecast, now, sunrise, sunset)
    try:
        alerts = _parse_api_alerts(current_payload)
    except UpdateFailed as err:
        _LOGGER.warning(
            "Unable to parse Időkép alerts; alert sensors will be unknown: %s", err
        )
        alerts = None

    if current[ATTR_API_NATIVE_TEMPERATURE] is None and not daily and not hourly:
        raise UpdateFailed(
            f"No weather data found in the Időkép API for {location!r}; "
            "the location may be wrong or the API response has changed"
        )

    return {
        ATTR_API_LOCATION: resolved_location,
        ATTR_API_ALERTS: alerts,
        ATTR_API_HAZARDS: hazards,
        ATTR_API_CURRENT: current,
        ATTR_API_HOURLY_FORECAST: hourly,
        ATTR_API_DAILY_FORECAST: daily,
    }


# ==========================================================================


async def async_request_headers(hass: HomeAssistant) -> dict[str, str]:
    """Return the HTTP headers: an honest User-Agent with versions."""
    integration = await async_get_integration(hass, DOMAIN)
    return {
        "User-Agent": USER_AGENT_TEMPLATE.format(
            integration_version=integration.version,
            ha_version=HA_VERSION,
        )
    }


class WeatherUpdateCoordinator(DataUpdateCoordinator):
    """Weather data update coordinator."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize coordinator."""
        self._location: str = entry.data[CONF_LOCATION]
        self._fallback_logged = False
        self._location_coordinates = _parse_stored_location_coordinates(
            entry.data.get(CONF_LOCATION_COORDINATES)
        )
        self._attr_supported_features = (
            WeatherEntityFeature.FORECAST_DAILY | WeatherEntityFeature.FORECAST_HOURLY
        )
        self.local_tz: tzinfo | None = None
        self.budapest_tz: tzinfo | None = None
        self.request_headers: dict | None = None
        self.local_tz_name = hass.config.time_zone or BUDAPEST_TZ_NAME
        _LOGGER.debug("Local time zone name: %s", self.local_tz_name)

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self._location}",
            update_interval=WEATHER_UPDATE_INTERVAL,
        )

    async def _async_update_data(self):
        """Update the data."""
        if self.local_tz is None:
            self.local_tz = await dt_util.async_get_time_zone(self.local_tz_name)
        if self.budapest_tz is None:
            self.budapest_tz = await dt_util.async_get_time_zone(BUDAPEST_TZ_NAME)

        if self.request_headers is None:
            self.request_headers = await async_request_headers(self.hass)
            _LOGGER.debug("Request User-Agent: %s", self.request_headers["User-Agent"])

        try:
            data = await FetchWeatherData(
                async_get_clientsession(self.hass),
                self._location,
                self.local_tz,
                self.budapest_tz,
                self.request_headers,
                forecast_days=self.config_entry.options.get(
                    CONF_FORECAST_DAYS, DEFAULT_FORECAST_DAYS
                ),
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Error fetching data from idokep.hu: {err}") from err

        if self._location_coordinates is not None:
            data[ATTR_API_LOCATION_COORDINATES] = self._location_coordinates

        resolved = data[ATTR_API_LOCATION]
        if (
            resolved
            and entry_unique_id(resolved) != entry_unique_id(self._location)
            and not self._fallback_logged
        ):
            self._fallback_logged = True
            _LOGGER.warning(
                "The Időkép API does not know the location %r and returns %r instead; "
                "please correct the location (Reconfigure)",
                self._location,
                resolved,
            )
        return data
