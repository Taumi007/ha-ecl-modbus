"""Tests for derived values, explanations, degree days and snapshots."""

from __future__ import annotations

from datetime import date

import pytest

from custom_components.ecl_modbus.core.applications import APPLICATIONS
from custom_components.ecl_modbus.core.backup import compare, factory_state, snapshot
from custom_components.ecl_modbus.core.codec import decode, encode
from custom_components.ecl_modbus.core.degree_days import DegreeDays
from custom_components.ecl_modbus.core.derived import (
    DERIVED,
    available,
    circuit_reason,
    compute_all,
)

APP = APPLICATIONS["p330_15"]

VALUES = {
    "supply_flow_temperature": 86.9,
    "supply_return_temperature": 39.1,
    "supply_flow_rate": 37.0,
    "circuit_1_flow_temperature": 40.9,
    "circuit_1_flow_target": 40.9,
    "circuit_1_return_temperature": 38.8,
    "circuit_1_return_limit": 55.0,
    "circuit_1_mode": "scheduled",
    "circuit_1_pump": True,
    "dhw_pump": False,
    "outdoor_temperature": 0.1,
}


def test_derived_inputs_exist() -> None:
    """Every input of a derived value is a register of the map."""
    keys = {r.key for r in APP.registers}
    for derived in DERIVED:
        assert set(derived.inputs) <= keys, derived.key
        assert derived.key not in keys


def test_derived_values() -> None:
    """Spread, deviation, calculated power and limits."""
    values = compute_all(DERIVED, VALUES)
    assert values["supply_spread"] == pytest.approx(47.8)
    assert values["supply_power_calculated"] == pytest.approx(2.06)
    assert values["circuit_1_spread"] == pytest.approx(2.1)
    assert values["circuit_1_deviation"] == 0
    assert values["circuit_1_return_limit_active"] is False
    # Missing input: no value.
    assert values["master_deviation"] is None


def test_available_needs_all_inputs() -> None:
    """A derived value exists only while all its inputs are read."""
    keys = {d.key for d in available(APP.default_keys())}
    assert "circuit_1_spread" in keys
    without = APP.default_keys() - {"circuit_1_return_temperature"}
    assert "circuit_1_spread" not in {d.key for d in available(without)}


@pytest.mark.parametrize(
    ("changes", "start"),
    [
        ({"circuit_1_mode": "frost_protection"}, "Frost protection"),
        ({"circuit_1_mode": "manual"}, "Manual mode"),
        ({"circuit_1_pump": False}, "Pump off"),
        ({"circuit_1_pump": False, "dhw_pump": True}, "Hot water priority"),
        # A charge that leaves the circuit running holds nothing back.
        ({"dhw_pump": True}, "Following the heat curve"),
        # The priority setting alone says nothing about a charge.
        ({"circuit_1_dhw_priority": True}, "Following the heat curve"),
        ({"circuit_1_return_temperature": 56.0}, "Return limit"),
        ({"circuit_1_flow_temperature": 30.0}, "Flow 30.0 °C is 10.9 K below"),
        ({}, "Following the heat curve: flow target 40.9 °C at 0.1 °C"),
    ],
)
def test_circuit_reason(changes: dict, start: str) -> None:
    """The thermostat says why the circuit does what it does."""
    assert circuit_reason({**VALUES, **changes}).text.startswith(start)


def test_circuit_reason_without_mode() -> None:
    """No reason before the mode is known."""
    assert circuit_reason({}) is None


def test_degree_days_full_day() -> None:
    """A covered cold day gives degree days and heat per degree day."""
    tracker = DegreeDays()
    day = date(2026, 12, 1)
    start = 1_000_000.0
    # 24 h at 2 °C, a reading every 15 min, 10 kWh per hour.
    for step in range(24 * 4 + 1):
        tracker.update(day, start + step * 900, 2.0, 100 + step * 2.5)
    assert tracker.update(date(2026, 12, 2), start + 97 * 900, 2.0, 343.0)
    result = tracker.result
    assert result["complete"]
    assert result["degree_days"] == pytest.approx(18.0)
    assert result["heat"] == pytest.approx(240.0)
    assert result["heat_per_degree_day"] == pytest.approx(240 / 18, rel=1e-3)
    # The state survives a restart.
    assert DegreeDays(tracker.as_dict()).result == result


def test_degree_days_warm_and_gaps() -> None:
    """Warm days count zero; a day with gaps gives no result."""
    tracker = DegreeDays()
    day = date(2026, 6, 1)
    for step in range(24 * 4 + 1):
        tracker.update(day, step * 900, 15.0, 0)
    tracker.update(date(2026, 6, 2), 97 * 900, 15.0, 0)
    assert tracker.result["degree_days"] == 0
    assert tracker.result["heat_per_degree_day"] is None

    gappy = DegreeDays()
    for step in range(10):
        gappy.update(day, step * 7200, 5.0, 0)  # 2 h gaps are not counted
    gappy.update(date(2026, 6, 2), 11 * 7200, 5.0, 0)
    assert gappy.result == {"day": "2026-06-01", "complete": False}


def test_snapshot_compare() -> None:
    """Raw words, the previous value and the factory setting."""
    motor = APP.by_key("param_11174")
    xp = APP.by_key("param_11184")
    registers = (motor, xp)
    old = snapshot(registers, {"param_11174": 0, "param_11184": 80})
    new = snapshot(registers, {"param_11174": 0, "param_11184": 60})
    assert new["param_11184"]["raw"] == 60
    rows = {r["key"]: r for r in compare(registers, new, old)}
    assert rows["param_11184"]["changed"]
    assert rows["param_11184"]["previous"] == 80
    assert rows["param_11184"]["factory_state"] == "changed"
    assert not rows["param_11174"]["changed"]
    # Factory "OFF" is one step below the range: 9 for "OFF, 10 bis 59".
    assert factory_state(motor, 9) == "same"
    assert factory_state(motor, 30) == "changed"
    assert factory_state(xp, 80) == "same"
    # List entries compare by option; "ml,l/h" is the option "ml, l/h".
    unit = APP.by_key("param_11115")
    assert factory_state(unit, "ml, l/h") == "same"
    assert factory_state(unit, "Wh, kW") == "changed"


def test_catalog_encoding() -> None:
    """Lists, OFF and tenths as checked on the controller's display."""
    motor = APP.by_key("param_11174")  # OFF, 10 bis 59
    assert motor.kind.value == "number" and motor.writable
    assert (motor.minimum, motor.maximum, motor.off_value) == (9, 59, 9)
    assert decode(motor, [9]) == 9
    assert encode(motor, 9) == [9]
    with pytest.raises(ValueError):
        encode(motor, 8)
    saving = APP.by_key("param_11011")  # OFF, -29 bis 10
    assert saving.off_value == -30
    assert encode(saving, -30) == [(-30) & 0xFFFF]
    influence = APP.by_key("param_11035")  # -9.9 bis 9.9
    assert decode(influence, [(-20) & 0xFFFF]) == -2.0
    assert encode(influence, -2.5) == [(-25) & 0xFFFF]
    target = APP.by_key("param_11020")  # AUSSEN; RAUM
    assert target.kind.value == "select"
    assert decode(target, [0]) == "AUSSEN"
    assert encode(target, "RAUM") == [1]
    meter = APP.by_key("param_11109")  # EM1; ...; OFF
    assert decode(meter, [5]) == "OFF"


def test_heat_unknown_after_days_offline() -> None:
    """The heat used while nothing was read does not count for one day."""
    tracker = DegreeDays()
    tracker.update(date(2026, 1, 1), 0, 0, 1000)
    tracker = DegreeDays(tracker.as_dict())
    start = 4 * 86400
    for hour in range(24):
        tracker.update(date(2026, 1, 5), start + hour * 3600, 0, 1400 + hour * 2)
    tracker = DegreeDays(tracker.as_dict())
    assert tracker.update(date(2026, 1, 6), start + 86400, 0, 1448)
    assert tracker.result["degree_days"] == 20
    assert tracker.result["heat"] is None
    assert tracker.result["heat_per_degree_day"] is None
    # The day after is measured normally again.
    for hour in range(1, 24):
        tracker.update(
            date(2026, 1, 6), start + 86400 + hour * 3600, 0, 1448 + hour * 2
        )
    tracker.update(date(2026, 1, 7), start + 2 * 86400, 0, 1496)
    assert tracker.result["heat"] == 48
