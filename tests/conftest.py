"""Fixtures for ECL Modbus tests."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import patch

from homeassistant.const import CONF_HOST, CONF_PORT
from modbus_connection.mock import MockModbusConnection, MockModbusUnit
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ecl_modbus.const import (
    CONF_APPLICATION,
    CONF_UNIT_ID,
    DOMAIN,
)

UNIT_ID = 254

# Raw words as an ECL Comfort 310 with P330.15 answers them.
RAW = {
    10200: 8,  # outdoor 0.08 °C
    10202: 4430,
    10203: 4090,
    10204: 3910,
    10205: 3880,
    10209: 5760,
    6005: 8690,
    6007: [0, 370],  # 37.0 L/h
    6009: [0, 20],  # 2.0 kW
    6013: [7, 46666],  # (7 << 16 | 46666) / 10 kWh
    15252: 4390,
    15254: 5500,
    11253: 4090,
    11255: 5500,
    3999: 0,
    4000: 0,
    4001: 0,
    4002: 0,
    4006: 1,
    4009: 0,
    11051: 0,
    15051: 1,
    4200: 1,
    4201: 1,
    11179: 210,
    11180: 170,
    11174: 10,
    12189: 550,
}


@pytest.fixture
def mock_unit() -> MockModbusUnit:
    """An in-memory controller."""
    unit = MockModbusConnection().for_unit(UNIT_ID)
    unit.holding.update(RAW)
    return unit


@pytest.fixture
def patch_modbus(mock_unit: MockModbusUnit) -> Generator[MockModbusUnit]:
    """Hand the in-memory controller to setup and the config flow."""

    class _Temporary:
        async def __aenter__(self):
            return mock_unit

        async def __aexit__(self, *args):
            return False

    with (
        patch(
            "custom_components.ecl_modbus.async_get_unit",
            return_value=mock_unit,
        ),
        patch(
            "custom_components.ecl_modbus.config_flow.async_get_temporary_unit",
            side_effect=lambda *args, **kwargs: _Temporary(),
        ),
    ):
        yield mock_unit


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A config entry for the controller."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="ECL310",
        unique_id=f"10.10.1.77:502:{UNIT_ID}",
        data={
            CONF_HOST: "10.10.1.77",
            CONF_PORT: 502,
            CONF_UNIT_ID: UNIT_ID,
            CONF_APPLICATION: "p330_15",
        },
    )
