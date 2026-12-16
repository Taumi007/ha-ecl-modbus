"""Tests for the pure Python core."""

from __future__ import annotations

from modbus_connection import IllegalDataAddressError, ModbusExceptionError
from modbus_connection.mock import MockModbusConnection
import pytest

from custom_components.ecl_modbus.core.applications import APPLICATIONS
from custom_components.ecl_modbus.core.codec import decode, encode
from custom_components.ecl_modbus.core.reader import (
    WriteVerifyError,
    plan_blocks,
    read_values,
    write_value,
)
from custom_components.ecl_modbus.core.registers import DataType, Group, Kind, Register

from .conftest import RAW

APP = APPLICATIONS["p330_15"]


def test_applications_are_consistent() -> None:
    """Every map passes its own checks."""
    for application in APPLICATIONS.values():
        application.validate()


def test_addresses_match_working_yaml() -> None:
    """Spot-check addresses against the YAML hub that ran on the controller."""
    assert APP.by_key("outdoor_temperature").address == 10200
    assert APP.by_key("supply_energy").address == 6013
    assert APP.by_key("circuit_1_mode").address == 4200
    assert APP.by_key("dhw_mode").address == 4201
    assert APP.by_key("dhw_setpoint").pnu == 12190


def test_decode_signed_and_scaled() -> None:
    """int16 is signed, scale and precision apply."""
    reg = APP.by_key("outdoor_temperature")
    assert decode(reg, [0xFFF6]) == -0.1
    assert decode(reg, [2150]) == 21.5


def test_decode_uint32_high_word_first() -> None:
    """32-bit values put the high word first."""
    reg = APP.by_key("supply_energy")
    assert decode(reg, [7, 46666]) == round(((7 << 16) | 46666) * 0.1, 1)


def test_decode_select_and_binary() -> None:
    """Selects map to option keys, unknown raw values to None."""
    mode = APP.by_key("circuit_1_mode")
    assert decode(mode, [1]) == "scheduled"
    assert decode(mode, [9]) is None
    assert decode(APP.by_key("circuit_1_pump"), [1]) is True
    assert decode(APP.by_key("circuit_1_pump"), [0]) is False
    # Only bit 0 counts, as with the YAML hub.
    assert decode(APP.by_key("circuit_1_dhw_priority"), [2]) is False
    assert decode(APP.by_key("circuit_1_dhw_priority"), [3]) is True


def test_encode_checks_range_and_options() -> None:
    """Nothing outside the allowed range is ever encoded."""
    setpoint = APP.by_key("dhw_setpoint")
    assert encode(setpoint, 55.5) == [555]
    with pytest.raises(ValueError):
        encode(setpoint, 70)
    with pytest.raises(ValueError):
        encode(APP.by_key("circuit_1_mode"), "party")
    with pytest.raises(ValueError):
        encode(APP.by_key("outdoor_temperature"), 1)
    assert encode(APP.by_key("circuit_1_mode"), "frost_protection") == [4]


def test_plan_blocks_merges_only_neighbours() -> None:
    """Gaps split blocks, neighbours merge, 32-bit spans count twice."""
    blocks = plan_blocks(APP.registers)
    by_start = {b.address: b for b in blocks}
    assert by_start[10202].count == 4  # 10202..10205
    assert by_start[10200].count == 1  # 10201 is not in the map
    assert by_start[3999].count == 4  # 3999..4002
    assert by_start[6007].count == 4  # two uint32 back to back (6007..6010)
    assert by_start[6013].count == 2  # 6011/6012 are not in the map
    covered = sorted(r.key for b in blocks for r in b.registers)
    assert covered == sorted(r.key for r in APP.registers)


def test_plan_blocks_respects_max_count() -> None:
    """A long run is split at max_count."""
    regs = [
        Register(key=f"r{i}", address=100 + i, kind=Kind.SENSOR, group=Group.GENERAL)
        for i in range(10)
    ]
    assert [b.count for b in plan_blocks(regs, max_count=4)] == [4, 4, 2]


async def test_read_values_against_mock() -> None:
    """All values decode from the raw words."""
    unit = MockModbusConnection().for_unit(254)
    unit.holding.update(RAW)
    values = await read_values(unit, APP.registers)
    assert values["outdoor_temperature"] == 0.1
    assert values["supply_power"] == 2.0
    assert values["circuit_1_mode"] == "scheduled"
    assert values["circuit_1_heat_curve"] == 1.0
    assert values["master_dhw_priority"] is True
    assert set(values) == {r.key for r in APP.registers}


async def test_refused_block_falls_back_to_single_reads() -> None:
    """One refused register does not blank its neighbours."""
    unit = MockModbusConnection().for_unit(254)
    unit.holding.update(RAW)
    unit.fail_read(10204, IllegalDataAddressError())
    values = await read_values(unit, APP.registers, rejected=(ModbusExceptionError,))
    assert values["supply_return_temperature"] is None
    assert values["master_flow_temperature"] == 44.3
    assert values["circuit_1_return_temperature"] == 38.8


async def test_write_value_reads_back() -> None:
    """A write is verified by reading the register again."""
    unit = MockModbusConnection().for_unit(254)
    unit.holding.update(RAW)
    reg = APP.by_key("circuit_1_comfort_setpoint")
    assert await write_value(unit, reg, 22.5) == 22.5
    assert unit.holding[11179] == 225


async def test_write_value_detects_refusal() -> None:
    """A controller that keeps the old value is reported."""
    unit = MockModbusConnection().for_unit(254)
    unit.holding.update(RAW)
    reg = APP.by_key("dhw_mode")
    events = []
    unit.on_write(events.append)
    # Simulate a controller that ignores the write.
    original = unit.write_register

    async def ignore(address: int, value: int) -> None:
        await original(address, unit.holding[address])

    unit.write_register = ignore  # type: ignore[method-assign]
    with pytest.raises(WriteVerifyError):
        await write_value(unit, reg, "comfort")


async def test_write_value_rejects_before_sending() -> None:
    """An out-of-range value never reaches the controller."""
    unit = MockModbusConnection().for_unit(254)
    unit.holding.update(RAW)
    events = []
    unit.on_write(events.append)
    with pytest.raises(ValueError):
        await write_value(unit, APP.by_key("circuit_1_heat_curve"), 9)
    assert events == []


def test_uint32_encode_round_trip() -> None:
    """32-bit encode is the inverse of decode."""
    reg = Register(
        key="x",
        address=1,
        kind=Kind.NUMBER,
        group=Group.GENERAL,
        data_type=DataType.UINT32,
        minimum=0,
        maximum=1_000_000,
        step=1,
    )
    assert decode(reg, encode(reg, 70000)) == 70000
