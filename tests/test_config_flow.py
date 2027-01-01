"""Tests for the config and options flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from modbus_connection import IllegalDataAddressError, ModbusConnectionError
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ecl_modbus.const import (
    CONF_APPLICATION,
    CONF_SCAN_INTERVAL,
    CONF_SLOW_INTERVAL,
    CONF_UNIT_ID,
    DOMAIN,
)

USER_INPUT = {
    CONF_NAME: "ECL310",
    CONF_HOST: " 192.0.2.77 ",
    CONF_PORT: 502,
    CONF_UNIT_ID: 254,
    CONF_APPLICATION: "p330_15",
}


async def test_user_flow(hass: HomeAssistant, patch_modbus) -> None:
    """A reachable controller creates an entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "ECL310"
    assert result["data"] == {
        CONF_HOST: "192.0.2.77",
        CONF_PORT: 502,
        CONF_UNIT_ID: 254,
        CONF_APPLICATION: "p330_15",
    }
    assert result["result"].unique_id == "192.0.2.77:502:254"


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (ModbusConnectionError("down"), "cannot_connect"),
        (IllegalDataAddressError(), "not_ecl"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, patch_modbus, error: Exception, key: str
) -> None:
    """Probe failures show an error and allow a retry."""
    patch_modbus.fail_read(10200, error)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": key}

    patch_modbus.fail_read(10200, None)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_already_configured(
    hass: HomeAssistant, patch_modbus, config_entry: MockConfigEntry
) -> None:
    """The same controller cannot be added twice."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(
    hass: HomeAssistant, patch_modbus, config_entry: MockConfigEntry
) -> None:
    """Poll intervals are stored as options."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={"registers": ["outdoor_temperature"]}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 30, CONF_SLOW_INTERVAL: 120}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # The register selection made in the panel survives.
    assert config_entry.options == {
        "registers": ["outdoor_temperature"],
        CONF_SCAN_INTERVAL: 30,
        CONF_SLOW_INTERVAL: 120,
    }
    coordinator = config_entry.runtime_data.coordinator
    assert coordinator.update_interval.total_seconds() == 30


async def test_reconfigure(
    hass: HomeAssistant, patch_modbus, config_entry: MockConfigEntry
) -> None:
    """Address and name can be changed."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_HOST: "192.0.2.78", CONF_NAME: "ECL"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data[CONF_HOST] == "192.0.2.78"
    assert config_entry.title == "ECL"


async def test_new_address_keeps_entities(
    hass: HomeAssistant, patch_modbus, config_entry: MockConfigEntry
) -> None:
    """Entities keep their ID, name and device when the address changes."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    before = er.async_entries_for_config_entry(registry, config_entry.entry_id)
    climate = next(e for e in before if e.domain == "climate")
    registry.async_update_entity(
        climate.entity_id, new_entity_id="climate.my_circuit", name="Mine"
    )
    device_id = climate.device_id

    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_HOST: "192.0.2.78"}
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    after = er.async_entries_for_config_entry(registry, config_entry.entry_id)
    assert len(after) == len(before)
    assert all(e.unique_id.startswith("192.0.2.78:502:254_") for e in after)
    kept = registry.async_get("climate.my_circuit")
    assert (kept.name, kept.device_id) == ("Mine", device_id)
    assert hass.states.get("climate.my_circuit").state == "heat"
    devices = dr.async_entries_for_config_entry(
        dr.async_get(hass), config_entry.entry_id
    )
    assert [d.id for d in devices] == [device_id]


async def test_reconfigure_to_a_known_controller(
    hass: HomeAssistant, patch_modbus, config_entry: MockConfigEntry
) -> None:
    """The address of another entry is refused."""
    config_entry.add_to_hass(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="192.0.2.78:502:254").add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_HOST: "192.0.2.78"}
    )
    assert result["reason"] == "already_configured"
    assert config_entry.data[CONF_HOST] == "192.0.2.77"
