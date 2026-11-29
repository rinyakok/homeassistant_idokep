"""API coordinator for Időkép weather stations."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_STATION_ID,
    CONF_STATION_USER,
    IDOKEP_API_BASE_URL,
    STATION_FIELDS,
)
from .coordinator import REQUEST_TIMEOUT, async_request_headers

_LOGGER = logging.getLogger(__name__)
STATION_UPDATE_INTERVAL = timedelta(minutes=10)
STATION_FIELD_KEYS = (
    "hom",
    "p",
    "szelirany",
    "szelero",
    "szellokes",
    "rh",
    "csap1",
    "csap24",
)


class StationNotFoundError(Exception):
    """The Időkép user has no station available through the API."""


class InvalidStationResponseError(Exception):
    """The station API returned an unusable response."""


@dataclass(frozen=True)
class StationProfile:
    """Station information used by the configuration flow."""

    station_id: str
    user: str
    place: str
    name: str

    @property
    def label(self) -> str:
        """Return the option label shown in the station selector."""
        return f"{self.place} — {self.name} ({self.station_id})"


def _station_id(payload: dict[str, Any]) -> str | None:
    """Return a valid station ID from an API response."""
    value = payload.get("id")
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    station_id = str(value).strip()
    return station_id or None


def _parse_station_timestamp(value: Any) -> int | None:
    """Parse an integer Unix timestamp and reject invalid or out-of-range data."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        timestamp = value
    elif isinstance(value, str) and value.strip().isascii() and value.strip().isdigit():
        try:
            timestamp = int(value.strip())
        except ValueError:
            return None
    else:
        return None

    if timestamp < 0:
        return None
    try:
        datetime.fromtimestamp(timestamp, UTC)
    except (OverflowError, OSError, ValueError):
        return None
    return timestamp


async def async_fetch_station_profile(
    session: aiohttp.ClientSession,
    user: str,
    request_headers: dict[str, str] | None,
) -> StationProfile:
    """Resolve the station associated with an Időkép user."""
    try:
        async with session.post(
            f"{IDOKEP_API_BASE_URL}/station_measurements/",
            json={"user": user, "fields": "hom"},
            headers=request_headers,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            response.raise_for_status()
            payload = await response.json()
    except aiohttp.ContentTypeError as err:
        raise InvalidStationResponseError from err
    except (TypeError, ValueError) as err:
        raise InvalidStationResponseError from err

    if not isinstance(payload, dict):
        raise InvalidStationResponseError
    station_id = _station_id(payload)
    if station_id is None:
        raise StationNotFoundError

    place = payload.get("helyseg")
    name = payload.get("fullnev")
    if not isinstance(place, str) or not place.strip():
        raise InvalidStationResponseError
    if not isinstance(name, str) or not name.strip():
        name = user
    return StationProfile(station_id, user, place.strip(), name.strip())


def _latest_measurements(
    payload: dict[str, Any],
) -> tuple[int | None, dict[str, float]]:
    """Extract the newest valid measurement values from a station response."""
    records = payload.get("data")
    if not isinstance(records, list):
        raise UpdateFailed("Időkép station response has no data list")

    timestamp: int | None = None
    latest: dict[str, float] = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        record_timestamp = _parse_station_timestamp(record.get("timestamp"))
        if record_timestamp is None:
            continue
        if timestamp is not None and record_timestamp <= timestamp:
            continue

        values: dict[str, float] = {}
        for field in STATION_FIELD_KEYS:
            value = record.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            number = float(value)
            if math.isfinite(number):
                values[field] = number
        timestamp = record_timestamp
        latest = values
    return timestamp, latest


async def async_fetch_station_data(
    session: aiohttp.ClientSession,
    user: str,
    request_headers: dict[str, str] | None,
) -> dict[str, Any]:
    """Fetch the station's measurements from the public Időkép API."""
    encoded_user = quote(user, safe="")
    encoded_fields = quote(STATION_FIELDS, safe=",")
    url = (
        f"{IDOKEP_API_BASE_URL}/station_measurements/"
        f"&user={encoded_user}&fields={encoded_fields}"
    )
    try:
        async with session.get(
            url,
            headers=request_headers,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            response.raise_for_status()
            payload = await response.json()
    except (aiohttp.ClientError, TimeoutError, TypeError, ValueError) as err:
        raise UpdateFailed(f"Error fetching Időkép station data: {err}") from err

    if not isinstance(payload, dict):
        raise UpdateFailed("Időkép station response is not a JSON object")
    station_id = _station_id(payload)
    if station_id is None:
        raise UpdateFailed("Időkép station response does not identify a station")
    timestamp, measurements = _latest_measurements(payload)
    return {
        "station_id": station_id,
        "place": payload.get("helyseg"),
        "name": payload.get("fullnev"),
        "timestamp": timestamp,
        "measurements": measurements,
    }


class StationUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch one station's latest readings every ten minutes."""

    config_entry: ConfigEntry

    def __init__(self, hass, entry: ConfigEntry) -> None:
        """Initialize the station coordinator."""
        self._user: str = entry.data[CONF_STATION_USER]
        self._station_id: str = entry.data[CONF_STATION_ID]
        self._request_headers: dict[str, str] | None = None
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"idokep station {self._station_id}",
            update_interval=STATION_UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Retrieve and validate the latest station readings."""
        if self._request_headers is None:
            self._request_headers = await async_request_headers(self.hass)
        data = await async_fetch_station_data(
            async_get_clientsession(self.hass),
            self._user,
            self._request_headers,
        )
        if data["station_id"] != self._station_id:
            raise UpdateFailed(
                f"Időkép user {self._user!r} resolved to unexpected station "
                f"{data['station_id']!r}"
            )
        return data
