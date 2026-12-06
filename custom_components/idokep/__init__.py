"""The Idokep Weather component."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_LOCATION,
    CONF_STATION_USER,
    CONFIG_FLOW_VERSION,
    DOMAIN,
    LEGACY_CONF_LOCATION,
    LEGACY_DEFAULT_TITLE,
    LEGACY_UNIQUE_ID,
    PLATFORMS,
    STATION_PLATFORMS,
    entry_unique_id,
    weather_unique_id,
)
from .coordinator import WeatherUpdateCoordinator
from .radar import (
    DATA_RADAR,
    RadarCardResourceView,
    RadarDataCoordinator,
    RadarIndexView,
    RadarTileView,
)
from .station import StationUpdateCoordinator

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
DATA_RUNTIME = f"{DOMAIN}_runtime"
OBSOLETE_ALERT_ENTITY_SUFFIXES = (
    "weather_alert",
    "alert_yellow",
    "alert_orange",
    "alert_red",
)


@dataclass
class IdokepData:
    """Runtime data definition."""

    coordinator: WeatherUpdateCoordinator


@dataclass
class IdokepStationData:
    """Runtime data for one configured weather station."""

    coordinator: StationUpdateCoordinator


@dataclass
class RadarRuntime:
    """Runtime state shared by all weather config entries."""

    coordinator: RadarDataCoordinator
    unsubscribe: Callable[[], None]
    entry_ids: set[str]


IdokepConfigEntry = ConfigEntry


def get_entry_data(
    hass: HomeAssistant, entry: ConfigEntry
) -> IdokepData | IdokepStationData:
    """Return the runtime data for a config entry."""
    return hass.data[DATA_RUNTIME][entry.entry_id]


def _remove_obsolete_alert_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the previous binary alert entities from the entity registry."""
    registry = er.async_get(hass)
    obsolete_unique_ids = {
        f"{entry.entry_id}_{suffix}" for suffix in OBSOLETE_ALERT_ENTITY_SUFFIXES
    }
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == "binary_sensor" and entity.unique_id in obsolete_unique_ids:
            registry.async_remove(entity.entity_id)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register authenticated radar API endpoints for the Lovelace card."""
    hass.http.register_view(RadarIndexView())
    hass.http.register_view(RadarCardResourceView())
    hass.http.register_view(RadarTileView())
    return True


async def async_setup_entry(hass: HomeAssistant, entry: IdokepConfigEntry) -> bool:
    """Set up one Időkép location or weather station."""
    if CONF_STATION_USER in entry.data:
        coordinator = StationUpdateCoordinator(hass, entry)
        await coordinator.async_config_entry_first_refresh()
        hass.data.setdefault(DATA_RUNTIME, {})[entry.entry_id] = IdokepStationData(
            coordinator
        )
        entry.async_on_unload(entry.add_update_listener(_async_reload_on_change))
        await hass.config_entries.async_forward_entry_setups(entry, STATION_PLATFORMS)
        return True

    coordinator = WeatherUpdateCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    _remove_obsolete_alert_entities(hass, entry)

    hass.data.setdefault(DATA_RUNTIME, {})[entry.entry_id] = IdokepData(coordinator)
    radar_runtime: RadarRuntime | None = hass.data.get(DATA_RADAR)
    if radar_runtime is None:
        radar_coordinator = RadarDataCoordinator(hass)
        unsubscribe = radar_coordinator.async_add_listener(lambda: None)
        radar_runtime = RadarRuntime(radar_coordinator, unsubscribe, set())
        hass.data[DATA_RADAR] = radar_runtime
        hass.async_create_task(radar_coordinator.async_refresh())
    radar_runtime.entry_ids.add(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_reload_on_change))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def get_radar_coordinator(
    hass: HomeAssistant, entry: ConfigEntry
) -> RadarUpdateCoordinator:
    """Return the global radar coordinator for its config entry."""
    return hass.data[DATA_RADAR][entry.entry_id]


async def _async_reload_on_change(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: IdokepConfigEntry) -> bool:
    """Unload a config entry."""
    is_station = CONF_STATION_USER in entry.data
    platforms = STATION_PLATFORMS if is_station else PLATFORMS
    unloaded = await hass.config_entries.async_unload_platforms(entry, platforms)
    if unloaded:
        hass.data[DATA_RUNTIME].pop(entry.entry_id, None)
        if is_station:
            return True
        radar_runtime: RadarRuntime | None = hass.data.get(DATA_RADAR)
        if radar_runtime is not None:
            radar_runtime.entry_ids.discard(entry.entry_id)
            if not radar_runtime.entry_ids:
                radar_runtime.unsubscribe()
                hass.data.pop(DATA_RADAR, None)
    return unloaded


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate old config entries to version 2.

    Two kinds of version 1 entries exist with this domain:
    - this integration before multiple locations: data {"name", "location_name"},
      fixed unique IDs ("IdokepWeatherUID...");
    - FabianGabor/HA-Idokep: data {"location"}, unique IDs already in the
      version 2 format.
    Entity IDs stay the same in both cases, so dashboards and automations
    keep working.
    """
    if entry.version > CONFIG_FLOW_VERSION:
        # Downgrade from a future version: not supported.
        return False

    if entry.version == 1:
        if LEGACY_CONF_LOCATION in entry.data:
            await _migrate_legacy_entry(hass, entry)
        else:
            hass.config_entries.async_update_entry(entry, version=2)
        _LOGGER.info("Migrated Időkép entry %s to version 2", entry.data[CONF_LOCATION])
    return True


async def _migrate_legacy_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Move a single-location entry of this integration to version 2."""
    location: str = entry.data[LEGACY_CONF_LOCATION]
    new_unique_ids = {
        f"{LEGACY_UNIQUE_ID}_native_temperature": f"{entry.entry_id}_temperature",
        f"{LEGACY_UNIQUE_ID}_condition": f"{entry.entry_id}_condition",
        LEGACY_UNIQUE_ID: weather_unique_id(entry.entry_id, location),
    }

    @callback
    def _new_unique_id(entity: er.RegistryEntry) -> dict | None:
        if entity.unique_id in new_unique_ids:
            return {"new_unique_id": new_unique_ids[entity.unique_id]}
        return None

    await er.async_migrate_entries(hass, entry.entry_id, _new_unique_id)

    # Keep the existing device (and its area) by moving it to the new ID.
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if (DOMAIN, LEGACY_UNIQUE_ID) in device.identifiers:
            device_registry.async_update_device(
                device.id, new_identifiers={(DOMAIN, entry.entry_id)}
            )

    hass.config_entries.async_update_entry(
        entry,
        data={CONF_LOCATION: location},
        unique_id=entry_unique_id(location),
        # Keep a title the user chose; replace the old default name.
        title=location if entry.title == LEGACY_DEFAULT_TITLE else entry.title,
        version=2,
    )
