"""Tests for the thermostat, water heater, derived sensors and snapshots."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.ecl_modbus.const import CONF_ROOM_SENSOR, DOMAIN
from custom_components.ecl_modbus.core.applications import APPLICATIONS


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _entity_id(hass: HomeAssistant, platform: str, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"192.0.2.77:502:254_{key}"
    )


async def test_thermostat_state(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Mode, setpoint, action, room sensor and reason."""
    hass.states.async_set("sensor.wohnzimmer", "21.3", {"device_class": "temperature"})
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_ROOM_SENSOR: "sensor.wohnzimmer"}
    )
    await _setup(hass, config_entry)
    entity_id = _entity_id(hass, "climate", "circuit_1_thermostat")
    state = hass.states.get(entity_id)
    assert state.state == "heat"
    assert state.attributes["preset_mode"] == "scheduled"
    assert state.attributes["temperature"] == 21.0
    assert state.attributes["current_temperature"] == 21.3
    assert state.attributes["hvac_action"] == "heating"
    assert state.attributes["setback_setpoint"] == 17.0
    assert state.attributes["reason"].startswith("Following the heat curve")
    assert state.attributes["reason_code"] == "heat_curve"
    assert "deprecated" not in caplog.text

    hass.states.async_set("sensor.wohnzimmer", "20.8")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).attributes["current_temperature"] == 20.8


async def test_thermostat_writes(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Setpoint goes to comfort, or setback in constant setback; off is frost."""
    await _setup(hass, config_entry)
    entity_id = _entity_id(hass, "climate", "circuit_1_thermostat")
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": entity_id, "temperature": 21.5},
        blocking=True,
    )
    assert patch_modbus.holding[11179] == 215

    await hass.services.async_call(
        "climate",
        "set_preset_mode",
        {"entity_id": entity_id, "preset_mode": "setback"},
        blocking=True,
    )
    assert patch_modbus.holding[4200] == 3
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": entity_id, "temperature": 16.5},
        blocking=True,
    )
    assert patch_modbus.holding[11180] == 165
    assert patch_modbus.holding[11179] == 215

    await hass.services.async_call(
        "climate", "turn_off", {"entity_id": entity_id}, blocking=True
    )
    assert patch_modbus.holding[4200] == 4
    assert hass.states.get(entity_id).state == "off"
    await hass.services.async_call(
        "climate", "turn_on", {"entity_id": entity_id}, blocking=True
    )
    assert patch_modbus.holding[4200] == 1


async def test_water_heater(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Tank temperature, setpoint and operation mode."""
    patch_modbus.holding[10209] = 5760
    await _setup(hass, config_entry)
    entity_id = _entity_id(hass, "water_heater", "dhw_water_heater")
    state = hass.states.get(entity_id)
    assert state.state == "scheduled"
    assert state.attributes["current_temperature"] == 57.6
    assert state.attributes["temperature"] == 55.0

    await hass.services.async_call(
        "water_heater",
        "set_temperature",
        {"entity_id": entity_id, "temperature": 60},
        blocking=True,
    )
    assert patch_modbus.holding[12189] == 600
    await hass.services.async_call(
        "water_heater",
        "set_operation_mode",
        {"entity_id": entity_id, "operation_mode": "comfort"},
        blocking=True,
    )
    assert patch_modbus.holding[4201] == 2
    await hass.services.async_call(
        "water_heater", "turn_off", {"entity_id": entity_id}, blocking=True
    )
    assert patch_modbus.holding[4201] == 4


async def test_derived_sensors(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Spreads, deviation, calculated power and return limit."""
    await _setup(hass, config_entry)
    spread = hass.states.get(_entity_id(hass, "sensor", "circuit_1_spread"))
    assert float(spread.state) == pytest.approx(2.1)
    assert spread.attributes["unit_of_measurement"] == "K"
    power = hass.states.get(_entity_id(hass, "sensor", "supply_power_calculated"))
    assert float(power.state) == pytest.approx(2.06)
    limit = _entity_id(hass, "binary_sensor", "circuit_1_return_limit_active")
    assert hass.states.get(limit).state == "off"
    assert _entity_id(hass, "sensor", "heat_per_degree_day") is not None


async def test_thermostat_removed_with_its_registers(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Deselecting the mode register removes the thermostat."""
    await _setup(hass, config_entry)
    app = config_entry.runtime_data.application
    keys = sorted(app.default_keys() - {"circuit_1_mode"})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/set_registers",
            "entry_id": config_entry.entry_id,
            "registers": keys,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert _entity_id(hass, "climate", "circuit_1_thermostat") is None
    assert _entity_id(hass, "water_heater", "dhw_water_heater") is not None


async def test_parameter_snapshots(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The button and the panel save snapshots that only read."""
    patch_modbus.holding[11183] = 80  # Xp, PNU 11184
    await _setup(hass, config_entry)
    writes = []
    patch_modbus.on_write(writes.append)

    button = _entity_id(hass, "button", "parameter_backup")
    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )
    patch_modbus.holding[11183] = 60
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "ecl_modbus/snapshot_create", "entry_id": config_entry.entry_id}
    )
    newest = (await client.receive_json())["result"]["id"]
    assert writes == []

    await client.send_json_auto_id(
        {"type": "ecl_modbus/snapshots", "entry_id": config_entry.entry_id}
    )
    snapshots = (await client.receive_json())["result"]["snapshots"]
    assert snapshots[0]["id"] == newest
    assert len(snapshots) == 2

    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/snapshot_get",
            "entry_id": config_entry.entry_id,
            "snapshot_id": newest,
        }
    )
    rows = {r["key"]: r for r in (await client.receive_json())["result"]["rows"]}
    xp = rows["param_11184"]
    assert xp["value"] == 60 and xp["previous"] == 80 and xp["changed"]
    assert xp["factory"] == "80" and xp["page"] == 94
    assert rows["circuit_1_comfort_setpoint"]["name"]

    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/snapshot_delete",
            "entry_id": config_entry.entry_id,
            "snapshot_id": newest,
        }
    )
    assert (await client.receive_json())["success"]
    assert len(config_entry.runtime_data.parameters.snapshots) == 1


async def test_websocket_lists_new_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The overview gets the thermostat first and the derived values."""
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "ecl_modbus/get"})
    (controller,) = (await client.receive_json())["result"]["controllers"]
    groups = {g["key"]: g["items"] for g in controller["groups"]}
    assert groups["circuit_1"][0]["kind"] == "climate"
    assert groups["dhw"][0]["kind"] == "water_heater"
    assert "circuit_1_spread" in {i["key"] for i in groups["circuit_1"]}
    assert "heat_per_degree_day" in {i["key"] for i in groups["supply"]}


async def test_catalog_parameter_write_and_platform_change(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """A selected parameter is a number that writes OFF; old sensors go."""
    patch_modbus.holding[11173] = 9  # Motorschutz, PNU 11174: OFF
    patch_modbus.holding[11019] = 0  # Optimiergröße, PNU 11020: AUSSEN
    registry = er.async_get(hass)
    config_entry.add_to_hass(hass)
    # Version 0.2 had the parameter as a sensor.
    old = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "192.0.2.77:502:254_param_11174",
        config_entry=config_entry,
    )
    app_keys = sorted(
        {"param_11174", "param_11020"} | APPLICATIONS["p330_15"].default_keys()
    )
    hass.config_entries.async_update_entry(
        config_entry, options={"registers": app_keys}
    )
    await _setup(hass, config_entry)
    assert registry.async_get(old.entity_id) is None

    motor = _entity_id(hass, "number", "param_11174")
    state = hass.states.get(motor)
    assert state.attributes["off"] is True
    assert state.attributes["min"] == 9
    await hass.services.async_call(
        "number", "set_value", {"entity_id": motor, "value": 20}, blocking=True
    )
    assert patch_modbus.holding[11173] == 20
    assert hass.states.get(motor).attributes["off"] is False

    target = _entity_id(hass, "select", "param_11020")
    assert hass.states.get(target).state == "AUSSEN"
    assert hass.states.get(target).attributes["options"] == ["AUSSEN", "RAUM"]


@pytest.mark.parametrize(
    ("domain", "key", "service_data", "expected"),
    [
        (
            "climate",
            "circuit_1_thermostat",
            {"temperature": 22, "hvac_mode": "off"},
            {"circuit_1_mode": "frost_protection", "circuit_1_comfort_setpoint": 22},
        ),
        (
            "water_heater",
            "dhw_water_heater",
            {"temperature": 50, "operation_mode": "comfort"},
            {"dhw_mode": "comfort", "dhw_setpoint": 50},
        ),
    ],
)
async def test_set_temperature_with_mode(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    domain: str,
    key: str,
    service_data: dict,
    expected: dict,
) -> None:
    """A mode given together with the temperature is written as well."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{config_entry.unique_id}_{key}"
    )
    await hass.services.async_call(
        domain,
        "set_temperature",
        {"entity_id": entity_id, **service_data},
        blocking=True,
    )
    data = config_entry.runtime_data.coordinator.data
    assert {k: data[k] for k in expected} == expected
