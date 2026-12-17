"""Tests for the mixer workshop."""

from __future__ import annotations

import math

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.ecl_modbus import mixer as mixer_module
from custom_components.ecl_modbus.core.applications import APPLICATIONS
from custom_components.ecl_modbus.core.mixer import (
    Sample,
    analyse,
    circuits_for,
    oscillation,
    runtime_ball_valve,
    runtime_seat_valve,
    ziegler_nichols,
)

PARAMS = {"xp": 18, "tn": 240, "runtime": 120, "nz": 1, "min_pulse": 20}


def _samples(
    seconds: int,
    error: callable,
    opening: callable = lambda t: False,
    closing: callable = lambda t: False,
) -> list[Sample]:
    return [
        Sample(
            t=float(t),
            flow=40.0 + error(t),
            target=40.0,
            opening=opening(t),
            closing=closing(t),
        )
        for t in range(seconds)
    ]


def test_calculators() -> None:
    """Run time and Ziegler-Nichols as in the manual (pp. 94, 96)."""
    assert runtime_seat_valve(5.0, 15) == 75
    assert runtime_ball_valve(90, 2) == 180
    assert ziegler_nichols(300, 10) == {"tn": 255, "xp": 22}
    assert ziegler_nichols(5000, 200) == {"tn": 999, "xp": 250}


def test_circuits_of_p330() -> None:
    """Both mixing circuits of P330.15 have all their registers."""
    keys = {r.key for r in APPLICATIONS["p330_15"].registers}
    assert [c.key for c in circuits_for(keys)] == ["circuit_1", "master"]


def test_oscillation_period_and_amplitude() -> None:
    """A sine of 300 s and 2 K is found with its period and amplitude."""
    times = list(range(1800))
    errors = [2 * math.sin(2 * math.pi * t / 300) for t in times]
    found = oscillation(times, errors, 0.3)
    assert found is not None
    assert abs(found["period"] - 300) < 5
    assert abs(found["amplitude"] - 2) < 0.1
    assert found["cycles"] >= 5
    assert oscillation(times, [0.1] * len(times), 0.3) is None


def test_short_measurement_asks_for_more() -> None:
    """Under ten minutes there is no verdict yet."""
    result = analyse(_samples(120, lambda t: 0), PARAMS)
    assert result["advice"] == [
        {"code": "collect_more", "params": {"minutes": 9}, "suggest": {}}
    ]
    assert result["in_zone"] == 100


def test_stable_circuit() -> None:
    """A flow inside the neutral zone is reported as stable."""
    result = analyse(
        _samples(
            900,
            lambda t: 0.2 * math.sin(t / 30),
            opening=lambda t: t % 300 == 0,
            closing=lambda t: t % 300 == 150,
        ),
        PARAMS,
    )
    assert result["in_zone"] == 100
    assert [a["code"] for a in result["advice"]] == ["stable"]


def test_oscillating_circuit_suggests_more_xp() -> None:
    """A steady oscillation wider than Nz asks for a higher Xp."""
    result = analyse(
        _samples(1800, lambda t: 2 * math.sin(2 * math.pi * t / 300)), PARAMS
    )
    advice = result["advice"][0]
    assert advice["code"] == "oscillating"
    assert advice["suggest"] == {"xp": 22, "tn": 255}
    assert abs(advice["params"]["period"] - 300) < 5


def test_critical_oscillation_gives_ziegler_nichols() -> None:
    """With Tn at 999 the oscillation is taken as the critical one."""
    params = {**PARAMS, "tn": 999, "xp": 10}
    result = analyse(
        _samples(1800, lambda t: 2 * math.sin(2 * math.pi * t / 300)), params
    )
    advice = result["advice"][0]
    assert advice["code"] == "critical"
    assert advice["suggest"]["xp"] == 22
    assert abs(advice["suggest"]["tn"] - 255) <= 2


def test_sluggish_circuit_suggests_less_xp() -> None:
    """A lasting offset without oscillation asks for about 10 % less Xp."""
    result = analyse(_samples(900, lambda t: -2.0), {**PARAMS, "xp": 45})
    assert result["advice"][0] == {
        "code": "sluggish",
        "params": {"mean_error": -2.0},
        "suggest": {"xp": 40},
    }


def test_saturated_valve() -> None:
    """A valve held open while the flow stays low cannot be tuned."""
    result = analyse(_samples(900, lambda t: -5.0, opening=lambda t: True), PARAMS)
    assert result["advice"][0]["code"] == "saturated_open"
    assert result["open_pulses"] == 1
    assert result["open_time"] == 900
    assert result["travel"] == 750


def test_busy_valve_suggests_wider_neutral_zone() -> None:
    """Many short pulses while in the zone ask for a wider Nz."""
    result = analyse(
        _samples(
            1200,
            lambda t: 0.1,
            opening=lambda t: t % 20 == 0,
            closing=lambda t: t % 20 == 10,
        ),
        PARAMS,
    )
    assert result["pulses_per_hour"] == 360
    assert result["reversals"] == 119
    codes = {a["code"]: a for a in result["advice"]}
    assert codes["valve_busy"]["suggest"] == {"nz": 2}


async def test_measuring_mode_reads_only(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A subscription streams samples and writes nothing."""
    monkeypatch.setattr(mixer_module, "INTERVAL", 0.01)
    for address, value in {11183: 18, 11184: 240, 11185: 120, 11186: 1}.items():
        patch_modbus.holding[address] = value
    patch_modbus.holding[11188] = 20
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    writes = []
    patch_modbus.on_write(writes.append)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "ecl_modbus/get"})
    controller = (await client.receive_json())["result"]["controllers"][0]
    assert controller["mixers"] == ["circuit_1", "master"]

    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_subscribe",
            "entry_id": config_entry.entry_id,
            "circuit": "circuit_1",
        }
    )
    first = await client.receive_json()
    assert first["type"] == "result"
    sub_id = first["id"]
    messages = []
    while not any(m["type"] == "sample" for m in messages) or not any(
        m["type"] == "parameters" for m in messages
    ):
        message = await client.receive_json()
        assert "event" in message, message
        messages.append(message["event"])
    assert messages[0]["type"] == "init"
    parameters = next(m for m in messages if m["type"] == "parameters")
    assert parameters["parameters"] == PARAMS
    sample = next(m for m in messages if m["type"] == "sample")
    assert sample["sample"]["flow"] == 40.9
    assert sample["sample"]["open"] == 0
    assert sample["analysis"]["samples"] >= 1

    await client.send_json_auto_id(
        {"type": "unsubscribe_events", "subscription": sub_id}
    )
    while (await client.receive_json()).get("type") != "result":
        pass
    sampler = config_entry.runtime_data.samplers["circuit_1"]
    assert not sampler.running
    assert writes == []


async def test_mixer_write_backs_up_first(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A confirmed write keeps a backup, then writes and reads back."""
    patch_modbus.holding[11183] = 18
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_write",
            "entry_id": config_entry.entry_id,
            "circuit": "circuit_1",
            "parameter": "xp",
            "value": 22,
        }
    )
    result = (await client.receive_json())["result"]
    assert result["parameters"]["xp"] == 22
    assert patch_modbus.holding[11183] == 22
    snapshots = config_entry.runtime_data.parameters.snapshots
    assert snapshots[0]["id"] == result["snapshot_id"]
    assert snapshots[0]["values"]["param_11184"]["value"] == 18

    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_write",
            "entry_id": config_entry.entry_id,
            "circuit": "circuit_1",
            "parameter": "xp",
            "value": 500,
        }
    )
    response = await client.receive_json()
    assert not response["success"]
    assert patch_modbus.holding[11183] == 22
