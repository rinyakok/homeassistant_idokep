"""Setup, entity and config flow tests with a real Home Assistant test instance."""

from __future__ import annotations

from types import SimpleNamespace
from zoneinfo import ZoneInfo

import aiohttp
import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep import DATA_RUNTIME, get_entry_data
from custom_components.idokep import sensor as sensor_module
from custom_components.idokep.const import (
    CONF_LOCATION_COORDINATES,
    CONF_STATION_ID,
    CONF_STATION_USER,
    DOMAIN,
)

from .conftest import FIXTURE_TIME, FakeClientSession


@pytest.fixture(autouse=True)
def _frozen_time(freezer):
    """All tests run at the fixed API fixture time."""
    freezer.move_to(FIXTURE_TIME)


def _device(hass: HomeAssistant, identifier: str) -> dr.DeviceEntry:
    """Return the Időkép device with this identifier."""
    (device,) = [
        d for d in dr.async_get(hass).devices if (DOMAIN, identifier) in d.identifiers
    ]
    return device


def _entry(
    location: str = "Érd",
    unique_id: str = "erd",
    coordinates: tuple[float, float] | None = None,
) -> MockConfigEntry:
    data = {"location": location}
    if coordinates is not None:
        data[CONF_LOCATION_COORDINATES] = list(coordinates)
    return MockConfigEntry(
        domain=DOMAIN,
        title=location,
        data=data,
        unique_id=unique_id,
        version=2,
    )


def _station_map_pages() -> dict[str, str]:
    """Return saved-format map data for two measurement points."""
    return {
        "/homerseklet_hu.json": json.dumps(
            {
                "meresek": [
                    [47.5, 19.1, 12.5, 1795198921, "Érd", "amator", "station-7"],
                    [47.68, 17.63, 9.0, 1795198921, "Győr", "amator", "station-8"],
                ]
            }
        ),
        "/szel": (
            "<script>window.szelterkep = "
            '{"allomasok":[[47.5,19.1,180,4,6,1795198921,'
            '"Érd","Automata","station-7",0],'
            "[47.68,17.63,90,3,5,1795198921,"
            '"Győr","Automata","station-8",0]]};</script>'
        ),
        "/csapadek": (
            "<script>(window.csapadekTerkepek = "
            "window.csapadekTerkepek || []).push("
            '{"allomasok":[[1795198921,47.5,19.1,2.4,'
            '"Érd","station-7",3.1],'
            "[1795198921,47.68,17.63,1.1,"
            '"Győr","station-8",1.3]]});</script>'
        ),
    }


def _smog_map_page() -> str:
    """Return a live-format smog map with two pollutants for Érd."""
    return (
        "<script>window.szmogTerkepek = [];"
        'window.szmogTerkepek.push({"allomasok":['
        '["erd-1",47.5,19.1,"Érd","Érd",1795198921,52,18,"OLM"]'
        "]});</script>"
    )


def _pollen_map_page() -> str:
    """Return the image-map tooltip data for Érd."""
    return (
        '<map name="pollen">'
        "<area onmouseover='Tip(\"<strong>Érd</strong><br/>"
        "<font>Pázsitfűfélék: alacsony</font><br/>"
        "<font>Útifű: nincs</font><br/>"
        "<font>Parlagfű: közepes</font>\")'>"
        "</map>"
    )


async def _setup(hass: HomeAssistant, entry: MockConfigEntry | None = None):
    entry = entry or _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_radar_entry_is_added_separately_and_only_once(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Radar sensors are explicitly added, remain global and cannot be duplicated."""
    await _setup(hass)
    await _setup(hass, _entry("Győr", "gyor"))

    radar_entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.data.get(CONF_RADAR_CONFIG_ENTRY)
    ]
    assert radar_entries == []

    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert flow["type"] is FlowResultType.MENU
    assert "radar" in flow["menu_options"]
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"next_step_id": "radar"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    radar_entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.data.get(CONF_RADAR_CONFIG_ENTRY)
    ]
    assert len(radar_entries) == 1
    radar_entry = radar_entries[0]
    assert radar_entry.unique_id == "idokep-radar"
    assert radar_entry.state is ConfigEntryState.LOADED
    assert len(hass.data[DATA_RADAR][radar_entry.entry_id].data) == 1

    registry = er.async_get(hass)
    entities = er.async_entries_for_config_entry(registry, radar_entry.entry_id)
    assert {entity.domain for entity in entities} == {"camera", "image"}
    assert len(entities) == 2

    duplicate = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_IMPORT},
        data={CONF_RADAR_CONFIG_ENTRY: True},
    )
    assert duplicate["type"] is FlowResultType.ABORT
    assert duplicate["reason"] == "already_configured"

    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert "radar" not in flow["menu_options"]


async def _start_user_flow(hass: HomeAssistant, location: str):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "location"}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": location}
    )


async def _start_station_flow(hass: HomeAssistant, user: str):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "station_user"}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STATION_USER: user}
    )


async def _start_reconfigure_flow(hass: HomeAssistant, entry: MockConfigEntry):
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )


# --- Entities ----------------------------------------------------------------


async def test_entities_of_a_new_location(hass: HomeAssistant, fake_idokep) -> None:
    """A location gets weather, forecast, alert, and binary sensors."""
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED

    assert hass.states.get("weather.idokep_erd").state == "cloudy"
    assert hass.states.get("weather.idokep_erd").attributes["temperature"] == 14
    assert hass.states.get("sensor.idokep_erd_temperature").state == "14"
    assert hass.states.get("sensor.idokep_erd_condition").state == "cloudy"

    registry = er.async_get(hass)
    entities = {
        e.unique_id: e.entity_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert {
        key: value
        for key, value in entities.items()
        if not key.startswith(f"{entry.entry_id}_alert_")
    } == {
        f"{entry.entry_id}_temperature": "sensor.idokep_erd_temperature",
        f"{entry.entry_id}_condition": "sensor.idokep_erd_condition",
        f"{entry.entry_id}_condition_hu": "sensor.idokep_erd_condition_hungarian",
        f"{entry.entry_id}_short_forecast": "sensor.idokep_erd_short_forecast",
        f"{entry.entry_id}_sunrise": "sensor.idokep_erd_sunrise",
        f"{entry.entry_id}_sunset": "sensor.idokep_erd_sunset",
        f"{entry.entry_id}_idokep_connectivity": "binary_sensor.idokep_erd_connection",
        f"{entry.entry_id}_storm_expected_1h": (
            "binary_sensor.idokep_erd_storm_in_the_next_hour"
        ),
        f"{entry.entry_id}_warning_forecast": "sensor.idokep_erd_warning_forecast",
        f"{entry.entry_id}_weather_erd": "weather.idokep_erd",
    }
    assert {
        key: value
        for key, value in entities.items()
        if key.startswith(f"{entry.entry_id}_alert_")
    } == {
        f"{entry.entry_id}_alert_{type_code}": (f"sensor.idokep_erd_{name}")
        for type_code, name in {
            "zivatar": "thunderstorm_alert",
            "szel": "wind_alert",
            "eso": "rain_alert",
            "onoseso": "freezing_rain_alert",
            "hofuvas": "blowing_snow_alert",
            "ho": "snow_alert",
            "kod": "fog_alert",
            "fagy": "frost_alert",
            "meleg": "heat_alert",
            "other": "other_alerts",
        }.items()
    }

    device = _device(hass, entry.entry_id)
    assert device.name == "Időkép Érd"
    assert device.configuration_url == "https://www.idokep.hu/idojaras/%C3%89rd"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert entry.entry_id not in hass.data[DATA_RUNTIME]


async def test_two_locations(hass: HomeAssistant, fake_idokep) -> None:
    """Several locations work side by side."""
    await _setup(hass)
    await _setup(hass, _entry("Győr", "gyor"))

    assert hass.states.get("weather.idokep_erd") is not None
    assert hass.states.get("weather.idokep_gyor") is not None
    assert hass.states.get("sensor.idokep_gyor_temperature").state == "14"
    assert any(url.endswith("/Gy%C5%91r/") for url in fake_idokep.requested)


@pytest.mark.parametrize("run", range(5))
async def test_weather_entity_survives_setup(
    hass: HomeAssistant, fake_idokep, run
) -> None:
    """The weather entity always exists after setup (was a race before)."""
    await _setup(hass)
    assert hass.states.get("weather.idokep_erd") is not None


async def test_entity_settings_survive_reload(hass: HomeAssistant, fake_idokep) -> None:
    """User changes to entities (here: a new name) are kept on reload."""
    entry = await _setup(hass)
    registry = er.async_get(hass)
    registry.async_update_entity(
        "sensor.idokep_erd_temperature", name="Kinti hőmérséklet"
    )

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get("sensor.idokep_erd_temperature").name == (
        "Kinti hőmérséklet"
    )


async def test_existing_entry_does_not_fetch_location_coordinates(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Entries without saved coordinates aren't geocoded during normal setup."""
    entry = await _setup(hass)
    assert not any("/api/city/" in url for url in fake_idokep.requested)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert not any("/api/city/" in url for url in fake_idokep.requested)


async def test_connection_error_retries_setup(hass: HomeAssistant, fake_idokep) -> None:
    """A network error makes Home Assistant retry later instead of crashing."""
    fake_idokep.error = aiohttp.ClientConnectionError("no network")
    entry = _entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_unknown_location_is_logged(
    hass: HomeAssistant, monkeypatch, caplog
) -> None:
    """An existing entry whose place the API doesn't know logs a warning once."""
    session = FakeClientSession()
    session.echo_location = False
    session.api_response["today"]["city"] = "Budapest"
    monkeypatch.setattr(
        "custom_components.idokep.coordinator.async_get_clientsession",
        lambda hass: session,
    )
    entry = await _setup(hass)
    await get_entry_data(hass, entry).coordinator.async_refresh()

    assert caplog.text.count("does not know the location 'Érd'") == 1


# --- Adding a location -------------------------------------------------------


async def test_user_flow_uses_idokep_spelling(hass: HomeAssistant, fake_idokep) -> None:
    """The place name is stored as idokep.hu writes it."""
    fake_idokep.echo_location = False  # "erd" shows the Érd page

    result = await _start_user_flow(hass, " erd ")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Érd"
    assert result["data"] == {
        "location": "Érd",
        CONF_LOCATION_COORDINATES: [47.3773, 18.9215],
    }
    assert result["result"].unique_id == "erd"
    assert fake_idokep.requested.count("https://androidapi.idokep.hu/api/city/") == 1
    assert fake_idokep.post_bodies == [{"city": "Érd"}]
    await hass.async_block_till_done()
    assert hass.states.get("weather.idokep_erd") is not None


async def test_smog_city_entry_creates_independent_sensors(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A selected smog city creates its own device and station sensors."""
    fake_idokep.pages["/szmog"] = _smog_map_page()
    result = await _start_city_flow(hass, "smog", "Érd")
    entry = result["result"]

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.data == {CONF_SMOG_CONFIG_ENTRY: True, CONF_SMOG_CITY: "Érd"}
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    coordinator = get_smog_data(hass, entry).coordinator
    assert list(coordinator.data["smog_sensors"]) == ["erd-1"]
    registry = er.async_get(hass)
    pm10_entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_smog_erd-1_pm10"
    )
    pm25_entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_smog_erd-1_pm25"
    )
    assert float(hass.states.get(pm10_entity_id).state) == 52
    assert float(hass.states.get(pm25_entity_id).state) == 18
    pm10 = hass.states.get(pm10_entity_id)
    assert pm10.attributes["station_id"] == "erd-1"
    assert pm10.attributes["source"] == "OLM"


async def test_pollen_city_entry_creates_independent_sensors(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A selected pollen city creates its own category sensors."""
    fake_idokep.pages["/pollen"] = _pollen_map_page()
    result = await _start_city_flow(hass, "pollen", "Érd")
    entry = result["result"]
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.data == {CONF_POLLEN_CONFIG_ENTRY: True, CONF_POLLEN_CITY: "Érd"}
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    coordinator = get_pollen_data(hass, entry).coordinator
    assert coordinator.data["pollen_sensors"] == {
        "grass": "alacsony",
        "plantain": "nincs",
        "ragweed": "közepes",
    }
    registry = er.async_get(hass)
    grass_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_pollen_grass"
    )
    assert hass.states.get(grass_id).state == "alacsony"
    assert hass.states.get(grass_id).attributes["location"] == "Érd"


async def test_pollen_update_failure_marks_sensors_unavailable(
    hass: HomeAssistant, fake_idokep, freezer
) -> None:
    """A failed pollen request is reflected by coordinator/entity availability."""
    fake_idokep.pages["/pollen"] = _pollen_map_page()
    result = await _start_city_flow(hass, "pollen", "Érd")
    entry = result["result"]
    await hass.async_block_till_done()

    coordinator = get_pollen_data(hass, entry).coordinator
    freezer.tick(delta=timedelta(minutes=2))
    fake_idokep.error = aiohttp.ClientConnectionError("no network")
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    grass_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_pollen_grass"
    )
    assert coordinator.last_update_success is False
    assert hass.states.get(grass_id).state == "unavailable"


async def test_empty_city_selection_does_not_create_entry_or_start_polling(
    hass: HomeAssistant, fake_idokep
) -> None:
    """An empty optional selector aborts before setting up a data coordinator."""
    fake_idokep.pages["/pollen"] = _pollen_map_page()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "pollen"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "city_not_selected"
    assert not hass.config_entries.async_entries(DOMAIN)
    assert sum(url.endswith("/pollen") for url in fake_idokep.requested) == 1


async def test_user_flow_place_unknown_to_idokep(hass: HomeAssistant) -> None:
    """The API's canonical city lets the flow detect a location fallback."""
    session = FakeClientSession()
    session.echo_location = False
    session.api_response["today"]["city"] = "Budapest"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "custom_components.idokep.config_flow.async_get_clientsession",
            lambda hass: session,
        )
        result = await _start_user_flow(hass, "Nincsilyenhely")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "location_fallback"}
    assert result["description_placeholders"] == {"shown": "Budapest"}


async def test_user_flow_current_api_unknown_location(
    hass: HomeAssistant, fake_idokep
) -> None:
    """The current API's unknown-location error is shown in the form."""
    fake_idokep.current_api_response = {"error": {"message": "Nincs ilyen város!"}}

    result = await _start_user_flow(hass, "Érd")

    assert result["errors"] == {"base": "location_not_found"}


async def test_user_flow_cannot_connect(hass: HomeAssistant, fake_idokep) -> None:
    """A network error gives a clear error and the form again."""
    fake_idokep.error = aiohttp.ClientConnectionError("no network")

    result = await _start_user_flow(hass, "Érd")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_can_continue_without_location_coordinates(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A failed city API geocode doesn't prevent weather setup."""
    fake_idokep.city_api_error = aiohttp.ClientConnectionError("no city API")

    result = await _start_user_flow(hass, "Érd")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        "location": "Érd",
        CONF_LOCATION_COORDINATES: None,
    }


async def test_user_flow_same_location_twice(hass: HomeAssistant, fake_idokep) -> None:
    """The same place can't be added twice."""
    _entry().add_to_hass(hass)

    result = await _start_user_flow(hass, "Érd")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_station_user_flow_registers_station_sensors(
    hass: HomeAssistant, fake_idokep
) -> None:
    """The station flow resolves a user, lets the user select it, then adds sensors."""
    result = await _start_station_flow(hass, "vorylacu")
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_STATION_ID: "159260"},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Csesztreg"
    assert result["data"] == {
        CONF_STATION_USER: "vorylacu",
        CONF_STATION_ID: "159260",
        "station_name": "vorylacu",
        "station_place": "Csesztreg",
    }
    assert result["result"].unique_id == "station_159260"
    assert fake_idokep.post_bodies[-1] == {"user": "vorylacu", "fields": "hom"}
    await hass.async_block_till_done()

    entry = result["result"]
    registry = er.async_get(hass)
    entities = {
        entity.unique_id: entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert len(entities) == 8
    temperature_id = entities[f"{entry.entry_id}_station_temperature"]
    assert hass.states.get(temperature_id).state == "-0.14"
    assert any(
        url.endswith(
            "/api/station_measurements/&user=vorylacu"
            "&fields=hom,p,szelirany,szelero,szellokes,rh,csap1,csap24"
        )
        for url in fake_idokep.requested
    )


async def test_station_user_flow_handles_unknown_user(
    hass: HomeAssistant, fake_idokep
) -> None:
    """An API result without a station ID is shown as a not-found error."""
    fake_idokep.station_api_response["id"] = ""

    result = await _start_station_flow(hass, "unknown")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "station_not_found"}


async def test_station_user_flow_handles_invalid_response(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Malformed station metadata is reported distinctly from a missing station."""
    fake_idokep.station_api_response["helyseg"] = None

    result = await _start_station_flow(hass, "vorylacu")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_station_response"}


async def test_station_user_flow_handles_connection_error(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Station API network failures leave the user on the input form."""
    fake_idokep.station_api_error = aiohttp.ClientConnectionError("no network")

    result = await _start_station_flow(hass, "vorylacu")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_station_reconfigure_updates_user_and_station(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Reconfiguring a station resolves the new user and station through the API."""
    result = await _start_station_flow(hass, "vorylacu")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STATION_ID: "159260"}
    )
    await hass.async_block_till_done()
    entry = result["result"]

    fake_idokep.station_api_response.update(
        {
            "helyseg": "Csólyospálos",
            "fullnev": "fonandi",
            "id": "660658",
        }
    )
    result = await _start_reconfigure_flow(hass, entry)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STATION_USER: "fonandi"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STATION_ID: "660658"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == "station_660658"
    assert entry.data[CONF_STATION_USER] == "fonandi"
    assert entry.data[CONF_STATION_ID] == "660658"


# --- Changing the location ---------------------------------------------------


async def _reconfigure(hass: HomeAssistant, entry: MockConfigEntry, location: str):
    result = await _start_reconfigure_flow(hass, entry)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": location}
    )
    await hass.async_block_till_done()
    return result


async def test_reconfigure_keeps_entity_ids(hass: HomeAssistant, fake_idokep) -> None:
    """A new location keeps the entity IDs, so automations keep working."""
    entry = await _setup(hass)

    result = await _reconfigure(hass, entry, "Győr")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        "location": "Győr",
        CONF_LOCATION_COORDINATES: [47.6875, 17.6504],
    }
    assert entry.title == "Győr"
    assert entry.unique_id == "gyor"
    registry = er.async_get(hass)
    weather = registry.async_get("weather.idokep_erd")
    assert weather.unique_id == f"{entry.entry_id}_weather_gyor"
    assert len(er.async_entries_for_config_entry(registry, entry.entry_id)) == 23
    assert hass.states.get("weather.idokep_erd") is not None
    assert sum("/api/city/" in url for url in fake_idokep.requested) == 1
    assert any(
        url.endswith("/api/current_weather/Gy%C5%91r/") for url in fake_idokep.requested
    )


async def test_reconfigure_to_existing_location(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A location that already has its own entry can't be chosen."""
    entry = await _setup(hass)
    _entry("Győr", "gyor").add_to_hass(hass)

    result = await _reconfigure(hass, entry, "Győr")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data == {"location": "Érd"}


async def test_reconfigure_error_shows_form(hass: HomeAssistant, fake_idokep) -> None:
    """A network error during reconfigure shows the form with the error."""
    entry = await _setup(hass)
    fake_idokep.error = aiohttp.ClientConnectionError("no network")

    result = await _reconfigure(hass, entry, "Győr")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_reconfigure_without_coordinates_clears_previous_city(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A failed geocode never leaves the previous city's marker coordinates."""
    entry = await _setup(hass, _entry(coordinates=(47.3773, 18.9215)))
    fake_idokep.city_api_error = aiohttp.ClientConnectionError("no city API")

    result = await _reconfigure(hass, entry, "Győr")

    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        "location": "Győr",
        CONF_LOCATION_COORDINATES: None,
    }
    attributes = hass.states.get("weather.idokep_erd").attributes
    assert "latitude" not in attributes
    assert "longitude" not in attributes


async def test_reconfigure_same_place_other_spelling(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Typing the same place differently keeps everything as it is."""
    entry = await _setup(hass)

    result = await _reconfigure(hass, entry, "ÉRD")

    assert result["reason"] == "reconfigure_successful"
    assert entry.unique_id == "erd"
    weather = er.async_get(hass).async_get("weather.idokep_erd")
    assert weather.unique_id == f"{entry.entry_id}_weather_erd"


# --- New sensors -------------------------------------------------------------


async def test_new_sensor_states(hass: HomeAssistant, fake_idokep) -> None:
    """Hungarian condition, short forecast, sun times and binary sensors."""
    await _setup(hass)

    assert hass.states.get("sensor.idokep_erd_condition_hungarian").state == (
        "erősen felhős"
    )
    assert (
        hass.states.get("sensor.idokep_erd_short_forecast").state
        == "Synthetic forecast title"
    )
    assert hass.states.get("sensor.idokep_erd_sunrise").state == (
        "2026-11-18T05:54:00+00:00"
    )
    assert hass.states.get("sensor.idokep_erd_sunset").state == (
        "2026-11-18T15:05:00+00:00"
    )
    assert hass.states.get("binary_sensor.idokep_erd_connection").state == "on"
    assert (
        hass.states.get("binary_sensor.idokep_erd_storm_in_the_next_hour").state
        == "off"
    )


async def test_location_radar_intensity_sensor(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A location with coordinates gets current and forecast radar sensors."""
    await _setup(hass, _entry(coordinates=(47.3773, 18.9215)))

    state = hass.states.get("sensor.idokep_erd_radar_intensity")
    forecast_30 = hass.states.get("sensor.idokep_erd_radar_intensity_in_30_minutes")
    forecast_60 = hass.states.get("sensor.idokep_erd_radar_intensity_in_60_minutes")

    assert state.state == "light"
    assert state.attributes["radar_frame_time"] == "2026-11-18T13:50:00Z"
    assert state.attributes["radar_pixel_color"] == "#00FF00"
    assert forecast_30.state == "moderate"
    assert forecast_30.attributes["forecast_minutes"] == 30
    assert forecast_30.attributes["forecast_time"] == "2026-11-18T14:20:00Z"
    assert forecast_30.attributes["radar_pixel_color"] == "#FFFF00"
    assert forecast_60.state == "heavy"
    assert forecast_60.attributes["forecast_minutes"] == 60
    assert forecast_60.attributes["forecast_time"] == "2026-11-18T14:50:00Z"
    assert forecast_60.attributes["radar_pixel_color"] == "#FF0000"


async def test_weather_extra_attributes(hass: HomeAssistant, fake_idokep) -> None:
    """Short forecast and current-hour rain values are exposed."""
    await _setup(hass, _entry(coordinates=(47.3773, 18.9215)))

    attributes = hass.states.get("weather.idokep_erd").attributes
    assert attributes["short_forecast"] == "Synthetic forecast title"
    assert attributes["precipitation"] == 0.0
    assert attributes["precipitation_probability"] == 0
    assert attributes["latitude"] == 47.3773
    assert attributes["longitude"] == 18.9215


async def test_saved_location_coordinates_survive_reload(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Stored coordinates are reused after setup without another city API request."""
    entry = await _setup(hass, _entry(coordinates=(47.3773, 18.9215)))
    assert sum("/api/city/" in url for url in fake_idokep.requested) == 0

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    attributes = hass.states.get("weather.idokep_erd").attributes
    assert attributes["latitude"] == 47.3773
    assert attributes["longitude"] == 18.9215
    assert sum("/api/city/" in url for url in fake_idokep.requested) == 0


async def test_connection_sensor_turns_off(hass: HomeAssistant, fake_idokep) -> None:
    """When updates fail, the connection sensor is off but still available."""
    entry = await _setup(hass)
    fake_idokep.error = aiohttp.ClientConnectionError("no network")

    await get_entry_data(hass, entry).coordinator.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.idokep_erd_connection").state == "off"
    assert hass.states.get("sensor.idokep_erd_temperature").state == "unavailable"


# --- Weather alerts ----------------------------------------------------------


async def test_warning_forecast_sensor(hass: HomeAssistant, fake_idokep) -> None:
    """Today's hazard note is the state; all days are in the attributes."""
    await _setup(hass)

    state = hass.states.get("sensor.idokep_erd_warning_forecast")
    assert state.state == "Hidegfront erős széllel"
    assert [day["description"] for day in state.attributes["days"]][:3] == [
        "Hidegfront erős széllel",
        "Sok eső",
        "Szeles nap",
    ]


async def test_warning_forecast_uses_budapest_date_at_timezone_boundary(
    freezer, monkeypatch
) -> None:
    """A local timezone on the previous date still sees Budapest's current hazard."""
    freezer.move_to("2026-11-18T07:30:00+00:00")
    monkeypatch.setattr(
        sensor_module,
        "dt_util",
        SimpleNamespace(
            now=sensor_module.dt_util.now,
            get_default_time_zone=lambda: ZoneInfo("America/Los_Angeles"),
        ),
    )

    assert (
        sensor_module._today_hazard(
            {
                "hazards": [
                    {"date": "2026-11-18", "description": "Szeles nap"},
                ]
            }
        )
        == "Szeles nap"
    )


async def test_alert_sensors_on_a_calm_day(hass: HomeAssistant, fake_idokep) -> None:
    """Each alert type has an explicit none state and zero numeric levels."""
    entry = await _setup(hass)
    registry = er.async_get(hass)
    alerts = {
        entity.unique_id: hass.states.get(entity.entity_id)
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.unique_id.startswith(f"{entry.entry_id}_alert_")
    }

    assert len(alerts) == 10
    for state in alerts.values():
        assert state.state == "none"
        assert state.attributes["level"] == 0
        assert state.attributes["now_level"] == 0
        assert state.attributes["today_level"] == 0


async def test_alert_sensors(hass: HomeAssistant, fake_idokep) -> None:
    """Each alert sensor exposes its current and today's severity separately."""
    fake_idokep.current_api_response["alert"] = {
        "now": [
            {"type": "szel", "level": 1},
            {"type": "zivatar", "level": 2},
            {"type": "szupercella", "level": 2},
        ],
        "today": [
            {"type": "szel", "level": 1},
            {"type": "zivatar", "level": 3},
            {"type": "szupercella", "level": 3},
        ],
    }
    await _setup(hass)

    wind = hass.states.get("sensor.idokep_erd_wind_alert")
    assert wind.state == "yellow"
    expected_wind_attributes = {
        "type": "wind",
        "description": "Szél",
        "level": 1,
        "now_level": 1,
        "today_level": 1,
        "periods": ["now", "today"],
    }
    assert all(
        wind.attributes.get(key) == value
        for key, value in expected_wind_attributes.items()
    )

    thunderstorm = hass.states.get("sensor.idokep_erd_thunderstorm_alert")
    assert thunderstorm.state == "red"
    assert thunderstorm.attributes["level"] == 3
    assert thunderstorm.attributes["now_level"] == 2
    assert thunderstorm.attributes["today_level"] == 3

    other = hass.states.get("sensor.idokep_erd_other_alerts")
    assert other.state == "red"
    expected_other_attributes = {
        "alert_data_available": True,
        "alert_count": 1,
        "level": 3,
        "now_level": 2,
        "today_level": 3,
        "alerts": [
            {
                "type_code": "szupercella",
                "description": "szupercella",
                "level": 3,
                "severity": "red",
                "now_level": 2,
                "today_level": 3,
                "periods": ["now", "today"],
            }
        ],
    }
    assert all(
        other.attributes.get(key) == value
        for key, value in expected_other_attributes.items()
    )


async def test_invalid_alert_data_keeps_weather_entities_available(
    hass: HomeAssistant, fake_idokep
) -> None:
    """A malformed alert block only makes alert sensors unknown."""
    fake_idokep.current_api_response["alert"] = {"now": []}
    entry = await _setup(hass)

    assert hass.states.get("sensor.idokep_erd_temperature").state == "14"
    assert hass.states.get("weather.idokep_erd").state == "cloudy"
    assert hass.states.get("sensor.idokep_erd_thunderstorm_alert").state == "unknown"
    assert (
        hass.states.get("sensor.idokep_erd_thunderstorm_alert").attributes[
            "alert_data_available"
        ]
        is False
    )
    coordinator_data = get_entry_data(hass, entry).coordinator.data
    assert coordinator_data["hourly_forecast"]
    assert coordinator_data["daily_forecast"]


async def test_legacy_alert_binary_entities_are_removed(
    hass: HomeAssistant, fake_idokep
) -> None:
    """Previously registered alert binaries are deleted during setup."""
    entry = _entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for suffix in ("weather_alert", "alert_yellow", "alert_orange", "alert_red"):
        registry.async_get_or_create(
            "binary_sensor",
            DOMAIN,
            f"{entry.entry_id}_{suffix}",
            config_entry=entry,
            suggested_object_id=f"idokep_erd_{suffix}",
        )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert not any(
        entity.unique_id.endswith(
            ("_weather_alert", "_alert_yellow", "_alert_orange", "_alert_red")
        )
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
    )


# --- Options -----------------------------------------------------------------


async def _daily_forecast(hass: HomeAssistant) -> list[dict]:
    response = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": "weather.idokep_erd", "type": "daily"},
        blocking=True,
        return_response=True,
    )
    return response["weather.idokep_erd"]["forecast"]


async def test_options_21_day_forecast(hass: HomeAssistant, fake_idokep) -> None:
    """Choosing 21 days reloads the entry with the full API forecast."""
    entry = await _setup(hass)
    assert len(await _daily_forecast(hass)) == 15

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"forecast_days": "21"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"forecast_days": 21}
    assert len(await _daily_forecast(hass)) == 21
    assert any("/api/weather/" in url for url in fake_idokep.requested)
