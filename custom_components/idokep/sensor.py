"""Sensors for the Idokep Weather service."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import IdokepConfigEntry, IdokepStationData, get_entry_data
from .const import (
    ATTR_API_ALERTS,
    ATTR_API_CONDITION,
    ATTR_API_CONDITION_HU,
    ATTR_API_CURRENT,
    ATTR_API_HAZARDS,
    ATTR_API_LOCATION_COORDINATES,
    ATTR_API_NATIVE_TEMPERATURE,
    ATTR_API_POLLEN_LOCATION,
    ATTR_API_POLLEN_SENSORS,
    ATTR_API_SHORT_FORECAST,
    ATTR_API_SMOG_SENSORS,
    ATTR_API_STATION_SENSORS,
    ATTR_API_SUNRISE,
    ATTR_API_SUNSET,
    ATTRIBUTION,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_STATION_PLACE,
    CONF_STATION_USER,
)
from .coordinator import (
    API_ALERT_TYPES,
    BUDAPEST_TZ_NAME,
    WeatherUpdateCoordinator,
)
from .entity import idokep_device_info, idokep_station_device_info
from .radar import (
    DATA_RADAR,
    RADAR_FORECAST_MINUTES,
    RADAR_INTENSITY_OPTIONS,
    RadarDataCoordinator,
)
from .station import StationUpdateCoordinator


@dataclass(frozen=True, kw_only=True)
class IdokepSensorEntityDescription(SensorEntityDescription):
    """Describes an Időkép sensor."""

    value_fn: Callable[[dict[str, Any]], StateType | datetime]
    attributes_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


@dataclass(frozen=True, kw_only=True)
class IdokepStationSensorEntityDescription(SensorEntityDescription):
    """Describes a weather station measurement sensor."""

    field: str


def _today_hazard(data: dict[str, Any]) -> str | None:
    """Return today's hazard note ("Szeles nap"), or None."""
    today = dt_util.now(ZoneInfo(BUDAPEST_TZ_NAME)).date().isoformat()
    notes = [
        h["description"] for h in data.get(ATTR_API_HAZARDS, []) if h["date"] == today
    ]
    return ", ".join(notes) or None


def _current(key: str) -> Callable[[dict[str, Any]], Any]:
    """Return a function that reads one value of the current weather."""
    return lambda data: data[ATTR_API_CURRENT].get(key)


def _station_value(key: str) -> Callable[[dict[str, Any]], Any]:
    """Return one value from a selected map station."""
    return lambda data: (
        data.get(ATTR_API_STATION_SENSORS, {}).get(key, {}).get("value")
        if data.get(ATTR_API_STATION_SENSORS, {}).get(key)
        else None
    )


def _station_attributes(key: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Return the location and timestamp for one map station measurement."""

    def attributes(data: dict[str, Any]) -> dict[str, Any]:
        observation = data.get(ATTR_API_STATION_SENSORS, {}).get(key)
        return (
            {name: value for name, value in observation.items() if name != "value"}
            if observation
            else {}
        )

    return attributes


def _pollen_value(key: str) -> Callable[[dict[str, Any]], StateType]:
    """Return one qualitative pollen level."""
    return lambda data: data.get(ATTR_API_POLLEN_SENSORS, {}).get(key)


def _pollen_attributes(data: dict[str, Any]) -> dict[str, Any]:
    """Return the location and source for pollen readings."""
    return {
        "location": data.get(ATTR_API_POLLEN_LOCATION),
        "source": "Időkép Pollentérkép",
    }


# The keys are part of the unique IDs; they match FabianGabor/HA-Idokep.
SENSOR_TYPES: tuple[IdokepSensorEntityDescription, ...] = (
    IdokepSensorEntityDescription(
        key="temperature",
        translation_key="temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current(ATTR_API_NATIVE_TEMPERATURE),
    ),
    IdokepSensorEntityDescription(
        key="condition",
        translation_key="condition",
        value_fn=_current(ATTR_API_CONDITION),
    ),
    IdokepSensorEntityDescription(
        key="condition_hu",
        translation_key="condition_hu",
        value_fn=_current(ATTR_API_CONDITION_HU),
    ),
    IdokepSensorEntityDescription(
        key="short_forecast",
        translation_key="short_forecast",
        value_fn=_current(ATTR_API_SHORT_FORECAST),
    ),
    IdokepSensorEntityDescription(
        key="sunrise",
        translation_key="sunrise",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_current(ATTR_API_SUNRISE),
    ),
    IdokepSensorEntityDescription(
        key="sunset",
        translation_key="sunset",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_current(ATTR_API_SUNSET),
    ),
    IdokepSensorEntityDescription(
        key="warning_forecast",
        translation_key="warning_forecast",
        value_fn=_today_hazard,
        attributes_fn=lambda data: {"days": data.get(ATTR_API_HAZARDS, [])},
    ),
)

POLLEN_SENSOR_TYPES: tuple[IdokepSensorEntityDescription, ...] = tuple(
    IdokepSensorEntityDescription(
        key=f"pollen_{category}",
        translation_key=f"pollen_{category}",
        value_fn=_pollen_value(category),
        attributes_fn=_pollen_attributes,
    )
    for category in POLLEN_CATEGORIES.values()
)

STATION_SENSOR_TYPES: tuple[IdokepSensorEntityDescription, ...] = (
    IdokepSensorEntityDescription(
        key="station_temperature",
        translation_key="station_temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_station_value("temperature"),
        attributes_fn=_station_attributes("temperature"),
    ),
    IdokepSensorEntityDescription(
        key="station_precipitation",
        translation_key="station_precipitation",
        native_unit_of_measurement=UnitOfLength.MILLIMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_station_value("precipitation"),
        attributes_fn=_station_attributes("precipitation"),
    ),
    IdokepSensorEntityDescription(
        key="station_wind_speed",
        translation_key="station_wind_speed",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_station_value("wind_speed"),
        attributes_fn=_station_attributes("wind_speed"),
    ),
    IdokepSensorEntityDescription(
        key="station_wind_gust",
        translation_key="station_wind_gust",
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_station_value("wind_gust"),
        attributes_fn=_station_attributes("wind_gust"),
    ),
)


def _alert_state(type_code: str) -> Callable[[dict[str, Any]], StateType]:
    """Return the severity state for one Időkép alert type."""

    def value(data: dict[str, Any]) -> StateType:
        alerts = data[ATTR_API_ALERTS]
        if alerts is None:
            return None
        return alerts[type_code]["severity"]

    return value


def _alert_attributes(type_code: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Return current and today's numeric levels for one alert type."""

    def attributes(data: dict[str, Any]) -> dict[str, Any]:
        alerts = data[ATTR_API_ALERTS]
        if alerts is None:
            return {"alert_data_available": False}
        alert = alerts[type_code]
        return {
            "type": alert["type"],
            "description": alert["description"],
            "level": alert["level"],
            "now_level": alert["now_level"],
            "today_level": alert["today_level"],
            "periods": alert["periods"],
        }

    return attributes


def _other_alerts(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return active records with API types that have no dedicated sensor."""
    alerts = data[ATTR_API_ALERTS]
    if alerts is None:
        return []
    return [
        {
            "type_code": type_code,
            "description": alert["description"],
            "level": alert["level"],
            "severity": alert["severity"],
            "now_level": alert["now_level"],
            "today_level": alert["today_level"],
            "periods": alert["periods"],
        }
        for type_code, alert in alerts.items()
        if type_code not in API_ALERT_TYPES and alert["level"] > 0
    ]


def _other_alert_state(data: dict[str, Any]) -> StateType:
    """Return the highest severity for active, unrecognized alert types."""
    alerts = data[ATTR_API_ALERTS]
    if alerts is None:
        return None
    other_alerts = _other_alerts(data)
    if not other_alerts:
        return "none"
    return max(other_alerts, key=lambda alert: alert["level"])["severity"]


def _other_alert_attributes(data: dict[str, Any]) -> dict[str, Any]:
    """Return details of active unrecognized alert types."""
    if data[ATTR_API_ALERTS] is None:
        return {"alert_data_available": False}
    alerts = _other_alerts(data)
    return {
        "alert_data_available": True,
        "alert_count": len(alerts),
        "level": max((alert["level"] for alert in alerts), default=0),
        "now_level": max((alert["now_level"] for alert in alerts), default=0),
        "today_level": max((alert["today_level"] for alert in alerts), default=0),
        "alerts": alerts,
    }


ALERT_SENSOR_TYPES: tuple[IdokepSensorEntityDescription, ...] = tuple(
    IdokepSensorEntityDescription(
        key=f"alert_{type_code}",
        translation_key=f"alert_{type_code}",
        icon="mdi:alert-outline",
        value_fn=_alert_state(type_code),
        attributes_fn=_alert_attributes(type_code),
    )
    for type_code in API_ALERT_TYPES
) + (
    IdokepSensorEntityDescription(
        key="alert_other",
        translation_key="alert_other",
        icon="mdi:alert-outline",
        value_fn=_other_alert_state,
        attributes_fn=_other_alert_attributes,
    ),
)

STATION_SENSOR_TYPES: tuple[IdokepStationSensorEntityDescription, ...] = (
    IdokepStationSensorEntityDescription(
        key="station_temperature",
        translation_key="station_temperature",
        field="hom",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_pressure",
        translation_key="station_pressure",
        field="p",
        native_unit_of_measurement="hPa",
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_wind_direction",
        translation_key="station_wind_direction",
        field="szelirany",
        native_unit_of_measurement="°",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_wind_speed",
        translation_key="station_wind_speed",
        field="szelero",
        native_unit_of_measurement="m/s",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_wind_gust",
        translation_key="station_wind_gust",
        field="szellokes",
        native_unit_of_measurement="m/s",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_humidity",
        translation_key="station_humidity",
        field="rh",
        native_unit_of_measurement="%",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_rain_intensity",
        translation_key="station_rain_intensity",
        field="csap1",
        native_unit_of_measurement="mm/h",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    IdokepStationSensorEntityDescription(
        key="station_daily_rain",
        translation_key="station_daily_rain",
        field="csap24",
        native_unit_of_measurement="mm",
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IdokepConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors for one location or weather station."""
    runtime = get_entry_data(hass, entry)
    if isinstance(runtime, IdokepStationData):
        async_add_entities(
            IdokepStationSensor(runtime.coordinator, description)
            for description in STATION_SENSOR_TYPES
        )
        return
    coordinator = runtime.coordinator
    entities: list[SensorEntity] = [
        IdokepSensor(coordinator, description)
        for description in (*SENSOR_TYPES, *ALERT_SENSOR_TYPES)
    ]
    coordinates = coordinator.data.get(ATTR_API_LOCATION_COORDINATES)
    radar_runtime = hass.data.get(DATA_RADAR)
    if coordinates is not None and radar_runtime is not None:
        entities.append(
            IdokepRadarIntensitySensor(radar_runtime.coordinator, entry, coordinates)
        )
        entities.extend(
            IdokepRadarForecastIntensitySensor(
                radar_runtime.coordinator, entry, coordinates, offset_minutes
            )
            for offset_minutes in RADAR_FORECAST_MINUTES
        )
    async_add_entities(entities)


class IdokepStationSensor(CoordinatorEntity[StationUpdateCoordinator], SensorEntity):
    """A map measurement from one independently configured station."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    entity_description: IdokepSensorEntityDescription

    def __init__(
        self,
        coordinator: StationUpdateCoordinator,
        description: IdokepSensorEntityDescription,
    ) -> None:
        """Initialize the station sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{description.key}"
        self._attr_device_info = idokep_station_device_info(coordinator.config_entry)

    @property
    def native_value(self) -> StateType | datetime:
        """Return the latest map measurement."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the station and measurement metadata."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)


class IdokepSensor(CoordinatorEntity[WeatherUpdateCoordinator], SensorEntity):
    """An Időkép sensor."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    entity_description: IdokepSensorEntityDescription

    def __init__(
        self,
        coordinator: WeatherUpdateCoordinator,
        description: IdokepSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = idokep_device_info(entry)

    @property
    def native_value(self) -> StateType | datetime:
        """Return the state of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes, if the sensor has any."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)


class IdokepStationSensor(CoordinatorEntity[StationUpdateCoordinator], SensorEntity):
    """A measurement sensor from one Időkép weather station."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    entity_description: IdokepStationSensorEntityDescription

    def __init__(
        self,
        coordinator: StationUpdateCoordinator,
        description: IdokepStationSensorEntityDescription,
    ) -> None:
        """Initialize the station sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = idokep_station_device_info(entry)

    @property
    def native_value(self) -> StateType:
        """Return the most recent value for this measurement."""
        return self.coordinator.data["measurements"].get(self.entity_description.field)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return station identity and measurement timestamp."""
        entry = self.coordinator.config_entry
        return {
            CONF_STATION_USER: entry.data[CONF_STATION_USER],
            CONF_STATION_ID: entry.data[CONF_STATION_ID],
            CONF_STATION_NAME: entry.data[CONF_STATION_NAME],
            CONF_STATION_PLACE: entry.data[CONF_STATION_PLACE],
            "measurement_timestamp": self.coordinator.data["timestamp"],
        }


class IdokepRadarIntensitySensor(CoordinatorEntity[RadarDataCoordinator], SensorEntity):
    """Estimate precipitation intensity from the latest radar image pixel."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(RADAR_INTENSITY_OPTIONS)
    _attr_icon = "mdi:weather-rainy"

    def __init__(
        self,
        coordinator: RadarDataCoordinator,
        entry: IdokepConfigEntry,
        coordinates: tuple[float, float],
    ) -> None:
        """Initialize the location's radar intensity sensor."""
        super().__init__(coordinator)
        self._coordinates = coordinates
        self._attr_unique_id = f"{entry.entry_id}_radar_intensity"
        self._attr_device_info = idokep_device_info(entry)
        self._attr_translation_key = "radar_intensity"

    @property
    def native_value(self) -> StateType:
        """Return the estimated radar intensity at the configured location."""
        reading = self.coordinator.intensity_at(*self._coordinates)
        return reading[0] if reading is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the source frame time and sampled radar color."""
        reading = self.coordinator.intensity_at(*self._coordinates)
        return {
            "radar_frame_time": self.coordinator.radar_frame_time,
            "radar_pixel_color": reading[1] if reading is not None else None,
        }


class IdokepRadarForecastIntensitySensor(
    CoordinatorEntity[RadarDataCoordinator], SensorEntity
):
    """Estimate forecast precipitation intensity from a radar image pixel."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(RADAR_INTENSITY_OPTIONS)
    _attr_icon = "mdi:weather-rainy"

    def __init__(
        self,
        coordinator: RadarDataCoordinator,
        entry: IdokepConfigEntry,
        coordinates: tuple[float, float],
        offset_minutes: int,
    ) -> None:
        """Initialize one forecast radar intensity sensor."""
        super().__init__(coordinator)
        self._coordinates = coordinates
        self._offset_minutes = offset_minutes
        self._attr_unique_id = f"{entry.entry_id}_radar_intensity_{offset_minutes}min"
        self._attr_device_info = idokep_device_info(entry)
        self._attr_translation_key = f"radar_intensity_{offset_minutes}min"

    @property
    def native_value(self) -> StateType:
        """Return the forecast radar intensity at the configured location."""
        reading = self.coordinator.forecast_intensity_at(
            self._offset_minutes, *self._coordinates
        )
        return reading[0] if reading is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the forecast time and sampled radar color."""
        reading = self.coordinator.forecast_intensity_at(
            self._offset_minutes, *self._coordinates
        )
        return {
            "forecast_minutes": self._offset_minutes,
            "forecast_time": self.coordinator.radar_forecast_times.get(
                self._offset_minutes
            ),
            "radar_pixel_color": reading[1] if reading is not None else None,
        }
