"""Config flow for Idokep Weather."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_API_LOCATION,
    CONF_FORECAST_DAYS,
    CONF_LOCATION,
    CONF_LOCATION_COORDINATES,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_STATION_PLACE,
    CONF_STATION_USER,
    CONFIG_FLOW_VERSION,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_STATION_UPDATE_INTERVAL,
    DOMAIN,
    FORECAST_DAYS_CHOICES,
    RADAR_CONFIG_ENTRY_TITLE,
    RADAR_CONFIG_ENTRY_UNIQUE_ID,
    STATION_UPDATE_INTERVAL_CHOICES,
    entry_unique_id,
    station_entry_unique_id,
    weather_unique_id,
)
from .coordinator import (
    BUDAPEST_TZ_NAME,
    FetchWeatherData,
    async_fetch_location_coordinates,
    async_request_headers,
)
from .station import (
    InvalidStationResponseError,
    StationNotFoundError,
    StationProfile,
    async_fetch_station_profile,
)

_LOGGER = logging.getLogger(__name__)


class LocationError(Exception):
    """The location can't be used; `error` is the translation key."""

    def __init__(self, error: str, shown: str | None = None) -> None:
        super().__init__(error)
        self.error = error
        self.shown = shown


async def async_validate_location(hass: HomeAssistant, location: str) -> str:
    """Check the location through Időkép and return its canonical API name.

    Some Időkép responses may resolve an unknown place to another city, so
    the API's returned city must match the one the user typed.
    """
    tz = await dt_util.async_get_time_zone(BUDAPEST_TZ_NAME)
    try:
        data = await FetchWeatherData(
            async_get_clientsession(hass),
            location,
            tz,
            tz,
            await async_request_headers(hass),
        )
    except UpdateFailed as err:
        if isinstance(err.__cause__, (aiohttp.ClientError, TimeoutError)):
            raise LocationError("cannot_connect") from err
        raise LocationError("location_not_found") from err
    except (aiohttp.ClientError, TimeoutError) as err:
        raise LocationError("cannot_connect") from err

    shown = data[ATTR_API_LOCATION]
    if shown is None:
        return location
    if entry_unique_id(shown) != entry_unique_id(location):
        raise LocationError("location_not_found", shown)
    return shown


def _schema(default: str | None = None) -> vol.Schema:
    return vol.Schema(
        {vol.Required(CONF_LOCATION, default=default or vol.UNDEFINED): TextSelector()}
    )


def _station_option(station: dict[str, str]) -> str:
    """Return a user-visible station option with its ID for disambiguation."""
    return f"{station['name']} ({station['id']})"


def _station_schema(stations: list[dict[str, str]]) -> vol.Schema:
    """Return a dropdown populated with available map stations."""
    return vol.Schema(
        {
            vol.Required(CONF_MEASUREMENT_POINT): SelectSelector(
                SelectSelectorConfig(
                    options=[_station_option(station) for station in stations],
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


def _city_schema(city_key: str, cities: list[str]) -> vol.Schema:
    """Return an optional city selector populated with available map data."""
    return vol.Schema(
        {
            vol.Optional(city_key): SelectSelector(
                SelectSelectorConfig(
                    options=cities,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


class IdokepConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for Idokep: one entry per location."""

    VERSION = CONFIG_FLOW_VERSION
    _station_profile: StationProfile | None = None
    _station_reconfigure_entry: ConfigEntry | None = None

    async def async_step_import(self, user_input: dict[str, Any]) -> FlowResult:
        """Create the integration's single global radar entry."""
        if not user_input.get(CONF_RADAR_CONFIG_ENTRY):
            return self.async_abort(reason="not_supported")
        await self.async_set_unique_id(RADAR_CONFIG_ENTRY_UNIQUE_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=RADAR_CONFIG_ENTRY_TITLE,
            data={CONF_RADAR_CONFIG_ENTRY: True},
        )

    async def async_step_radar(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Add the single global radar image and stream entry."""
        await self.async_set_unique_id(RADAR_CONFIG_ENTRY_UNIQUE_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=RADAR_CONFIG_ENTRY_TITLE,
            data={CONF_RADAR_CONFIG_ENTRY: True},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> IdokepOptionsFlow:
        """Return the options flow."""
        return IdokepOptionsFlow(config_entry)

    async def _async_check(
        self, user_input: dict[str, Any]
    ) -> tuple[
        str | None,
        tuple[float, float] | None,
        dict[str, str],
        dict[str, str],
    ]:
        """Validate the location and fetch its coordinates."""
        try:
            name = await async_validate_location(
                self.hass, user_input[CONF_LOCATION].strip()
            )
        except LocationError as err:
            placeholders = {"shown": err.shown or ""}
            error = "location_fallback" if err.shown else err.error
            return None, None, {"base": error}, placeholders

        try:
            coordinates = await async_fetch_location_coordinates(
                async_get_clientsession(self.hass),
                name,
                await async_request_headers(self.hass),
            )
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            _LOGGER.warning(
                "Unable to fetch coordinates for Időkép location %r: %s", name, err
            )
            coordinates = None
        else:
            if coordinates is None:
                _LOGGER.warning(
                    "No valid Időkép coordinates found for location %r", name
                )
        return name, coordinates, {}, {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose whether to add a location or weather station."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["location", "station_user"],
        )

    async def async_step_location(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Add a location."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            name, coordinates, errors, placeholders = await self._async_check(
                user_input
            )
            if name is not None:
                await self.async_set_unique_id(entry_unique_id(name))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_LOCATION: name,
                        CONF_LOCATION_COORDINATES: (
                            list(coordinates) if coordinates is not None else None
                        ),
                    },
                )

        return self.async_show_form(
            step_id="location",
            data_schema=_schema((user_input or {}).get(CONF_LOCATION)),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_station_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Resolve the station associated with an Időkép user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user = user_input[CONF_STATION_USER].strip()
            if not user:
                errors["base"] = "invalid_station_user"
            else:
                try:
                    self._station_profile = await async_fetch_station_profile(
                        async_get_clientsession(self.hass),
                        user,
                        await async_request_headers(self.hass),
                    )
                except StationNotFoundError:
                    errors["base"] = "station_not_found"
                except InvalidStationResponseError:
                    _LOGGER.error(
                        "Invalid Időkép station response while resolving user %r",
                        user,
                    )
                    errors["base"] = "invalid_station_response"
                except (aiohttp.ClientError, TimeoutError) as err:
                    _LOGGER.warning(
                        "Unable to resolve Időkép station user %r: %s", user, err
                    )
                    errors["base"] = "cannot_connect"
                else:
                    return await self.async_step_station()

        old_user = (
            self._station_reconfigure_entry.data.get(CONF_STATION_USER)
            if self._station_reconfigure_entry is not None
            else None
        )
        return self.async_show_form(
            step_id="station_user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_STATION_USER,
                        default=(user_input or {}).get(CONF_STATION_USER, old_user)
                        or vol.UNDEFINED,
                    ): TextSelector()
                }
            ),
            errors=errors,
        )

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm the station found for the supplied Időkép user."""
        profile = self._station_profile
        if profile is None:
            return await self.async_step_station_user()

        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get(CONF_STATION_ID) != profile.station_id:
                errors["base"] = "invalid_station_selection"
            else:
                data = {
                    CONF_STATION_USER: profile.user,
                    CONF_STATION_ID: profile.station_id,
                    CONF_STATION_NAME: profile.name,
                    CONF_STATION_PLACE: profile.place,
                }
                unique_id = f"station_{profile.station_id}"
                entry = self._station_reconfigure_entry
                if entry is not None:
                    if unique_id != entry.unique_id:
                        await self.async_set_unique_id(unique_id)
                        self._abort_if_unique_id_configured()
                    return self.async_update_reload_and_abort(
                        entry,
                        unique_id=unique_id,
                        title=profile.place,
                        data_updates=data,
                    )

                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=profile.place, data=data)

        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION_ID): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                {
                                    "label": profile.label,
                                    "value": profile.station_id,
                                }
                            ],
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Change the location of an existing entry."""
        entry = self._get_reconfigure_entry()
        if CONF_STATION_USER in entry.data:
            self._station_reconfigure_entry = entry
            return await self.async_step_station_user(user_input)

        old_location: str = entry.data[CONF_LOCATION]
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            name, coordinates, errors, placeholders = await self._async_check(
                user_input
            )
            if name is not None:
                coordinates_data = (
                    list(coordinates) if coordinates is not None else None
                )
                stored_coordinates = entry.data.get(CONF_LOCATION_COORDINATES)
                if (
                    coordinates_data is None
                    and entry_unique_id(name) == entry_unique_id(old_location)
                    and isinstance(stored_coordinates, (list, tuple))
                    and len(stored_coordinates) == 2
                ):
                    coordinates_data = list(stored_coordinates)
                new_unique_id = entry_unique_id(name)
                if new_unique_id != entry.unique_id:
                    await self.async_set_unique_id(new_unique_id)
                    self._abort_if_unique_id_configured()
                self._move_weather_entity(entry.entry_id, old_location, name)
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=new_unique_id,
                    title=name if entry.title == old_location else entry.title,
                    data_updates={
                        CONF_LOCATION: name,
                        CONF_LOCATION_COORDINATES: coordinates_data,
                    },
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(old_location),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _move_weather_entity(self, entry_id: str, old: str, new: str) -> None:
        """Keep the weather entity (and its entity ID) when the location changes.

        Its unique ID contains the location, like in HA-Idokep.
        """
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id(
            "weather", DOMAIN, weather_unique_id(entry_id, old)
        )
        if entity_id is None:
            return
        new_id = weather_unique_id(entry_id, new)
        if registry.async_get(entity_id).unique_id != new_id:
            registry.async_update_entity(entity_id, new_unique_id=new_id)


class IdokepOptionsFlow(OptionsFlow):
    """Options of one location."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Store the entry explicitly for Home Assistant versions before 2024.11."""
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose 15 or 21 days."""
        if CONF_STATION_USER in self._config_entry.data:
            return await self.async_step_station(user_input)

        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_STATION_UPDATE_INTERVAL: int(
                        user_input[CONF_STATION_UPDATE_INTERVAL]
                    )
                }
            )

        interval = self._config_entry.options.get(
            CONF_STATION_UPDATE_INTERVAL, DEFAULT_STATION_UPDATE_INTERVAL
        )
        if current not in FORECAST_DAYS_CHOICES:
            current = DEFAULT_FORECAST_DAYS
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_STATION_UPDATE_INTERVAL, default=str(interval)
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                str(minutes)
                                for minutes in STATION_UPDATE_INTERVAL_CHOICES
                            ],
                            mode=SelectSelectorMode.LIST,
                            translation_key=CONF_STATION_UPDATE_INTERVAL,
                        )
                    )
                }
            ),
        )

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Explain how station entries are reconfigured."""
        if user_input is not None:
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema({}),
        )
