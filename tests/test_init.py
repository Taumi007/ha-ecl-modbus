"""Tests for setup, entities, writes and the websocket command."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from modbus_connection import ModbusConnectionError
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.ecl_modbus.const import DOMAIN


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _entity_id(hass: HomeAssistant, platform: str, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"192.0.2.77:502:254_{key}"
    )
    assert entity_id is not None
    return entity_id


@pytest.mark.usefixtures("patch_modbus")
async def test_setup_creates_entities(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Every register becomes an entity with its value."""
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    state = hass.states.get(_entity_id(hass, "sensor", "supply_power"))
    assert state.state == "2.0"
    assert state.attributes["unit_of_measurement"] == "kW"
    assert state.attributes["pnu"] == 6010

    assert (
        hass.states.get(_entity_id(hass, "binary_sensor", "circuit_1_pump")).state
        == "on"
    )
    mode = hass.states.get(_entity_id(hass, "select", "circuit_1_mode"))
    assert mode.state == "scheduled"
    assert "frost_protection" in mode.attributes["options"]
    assert hass.states.get(_entity_id(hass, "number", "dhw_setpoint")).state == "55.0"


async def test_no_write_during_setup_and_polling(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Setup and polling only ever read."""
    writes = []
    patch_modbus.on_write(writes.append)
    await _setup(hass, config_entry)
    await config_entry.runtime_data.coordinator.async_refresh()
    assert writes == []


async def test_select_writes_and_verifies(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Choosing a mode writes the raw value and shows it at once."""
    await _setup(hass, config_entry)
    entity_id = _entity_id(hass, "select", "dhw_mode")
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "comfort"},
        blocking=True,
    )
    assert patch_modbus.holding[4201] == 2
    assert hass.states.get(entity_id).state == "comfort"


async def test_number_writes_scaled_value(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """A setpoint is written in tenths of a degree."""
    await _setup(hass, config_entry)
    entity_id = _entity_id(hass, "number", "circuit_1_comfort_setpoint")
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": 21.5}, blocking=True
    )
    assert patch_modbus.holding[11179] == 215
    assert hass.states.get(entity_id).state == "21.5"


async def test_number_out_of_range_is_refused(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Home Assistant refuses values outside the register's range."""
    await _setup(hass, config_entry)
    writes = []
    patch_modbus.on_write(writes.append)
    entity_id = _entity_id(hass, "number", "dhw_setpoint")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id, "value": 90}, blocking=True
        )
    assert writes == []


async def test_write_error_is_reported(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """A failed write surfaces as an error, not silently."""
    await _setup(hass, config_entry)
    patch_modbus.fail_write(11174, ModbusConnectionError("down"))
    entity_id = _entity_id(hass, "number", "circuit_1_heat_curve")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id, "value": 1.2}, blocking=True
        )


async def test_controller_down_marks_unavailable(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Communication errors make the entities unavailable."""
    await _setup(hass, config_entry)
    patch_modbus.fail_requests(ModbusConnectionError("down"))
    await config_entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert (
        hass.states.get(_entity_id(hass, "sensor", "supply_power")).state
        == "unavailable"
    )


async def test_setup_retries_when_unreachable(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """An unreachable controller sets up again later."""
    patch_modbus.fail_requests(ModbusConnectionError("down"))
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_websocket_get(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The panel gets groups with entity IDs and write limits."""
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "ecl_modbus/get"})
    msg = await client.receive_json()
    assert msg["success"]
    (controller,) = msg["result"]["controllers"]
    assert controller["application"] == "P330.15"
    groups = {g["key"]: g for g in controller["groups"]}
    assert list(groups) == ["general", "supply", "master", "circuit_1", "dhw"]
    curve = next(
        i for i in groups["circuit_1"]["items"] if i["key"] == "circuit_1_heat_curve"
    )
    assert curve["writable"] and curve["min"] == 0.1 and curve["max"] == 4.0
    assert curve["entity_id"].startswith("number.")


async def test_unload(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """The entry unloads and the panel goes away."""
    await _setup(hass, config_entry)
    assert "ecl-modbus" in hass.data["frontend_panels"]
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert "ecl-modbus" not in hass.data["frontend_panels"]


async def test_only_default_registers_are_read(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus
) -> None:
    """Catalog parameters stay off until the user turns them on."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data.coordinator
    application = config_entry.runtime_data.application
    assert len(application.registers) > len(coordinator.registers)
    assert {r.key for r in coordinator.registers} == application.default_keys()
    assert (
        er.async_get(hass).async_get_entity_id(
            "number", DOMAIN, "192.0.2.77:502:254_param_11174"
        )
        is None
    )


async def test_websocket_registers_and_selection(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The settings page lists every register and changes what is read."""
    patch_modbus.holding[11173] = 15
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)

    await client.send_json_auto_id(
        {"type": "ecl_modbus/registers", "entry_id": config_entry.entry_id}
    )
    msg = await client.receive_json()
    assert msg["success"]
    registers = {r["key"]: r for r in msg["result"]["registers"]}
    motor = registers["param_11174"]
    assert not motor["enabled"] and not motor["default"]
    assert motor["pnu"] == 11174 and motor["page"] == 94
    assert registers["circuit_1_heat_curve"]["enabled"]
    # Curated registers are named from the translations, not by key.
    assert registers["circuit_1_heat_curve"]["name"] != "circuit_1_heat_curve"

    # Turn the motor protection on and the outdoor temperature off.
    enabled = [k for k, r in registers.items() if r["enabled"]]
    enabled.remove("outdoor_temperature")
    enabled.append("param_11174")
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/set_registers",
            "entry_id": config_entry.entry_id,
            "registers": enabled,
        }
    )
    msg = await client.receive_json()
    assert msg["success"]
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.options["registers"] == enabled
    motor_id = _entity_id(hass, "number", "param_11174")
    state = hass.states.get(motor_id)
    assert float(state.state) == 15
    assert state.attributes["manual_page"] == 94
    assert state.attributes["off_value"] == 9 and not state.attributes["off"]
    entry = er.async_get(hass).async_get(motor_id)
    assert entry.entity_category is EntityCategory.CONFIG
    # The entity of the register no longer read is gone.
    assert (
        er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, "192.0.2.77:502:254_outdoor_temperature"
        )
        is None
    )


async def test_websocket_set_registers_rejects_unknown(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Unknown keys are refused and nothing is stored."""
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/set_registers",
            "entry_id": config_entry.entry_id,
            "registers": ["nope"],
        }
    )
    msg = await client.receive_json()
    assert not msg["success"]
    assert "registers" not in config_entry.options


async def test_degree_days_are_saved_while_polling(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Polling faster than the save interval does not put the save off."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    key = f"ecl_modbus.{config_entry.entry_id}.degree_days"
    first = hass_storage[key]["data"]["last_time"]
    coordinator = config_entry.runtime_data.coordinator
    await coordinator.async_refresh()
    assert hass_storage[key]["data"]["last_time"] == first
    monkeypatch.setattr(
        "custom_components.ecl_modbus.coordinator.DEGREE_DAYS_SAVE_INTERVAL", 0
    )
    await coordinator.async_refresh()
    assert hass_storage[key]["data"]["last_time"] > first

    # Removing the entry leaves no files behind.
    await config_entry.runtime_data.parameters.async_create(coordinator)
    assert await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert not [k for k in hass_storage if k.startswith("ecl_modbus.")]
