"""Tests for the automatic calibration."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
import math
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.ecl_modbus import (
    calibration as calibration_module,
    mixer as mixer_module,
)
from custom_components.ecl_modbus.core.calibration import (
    StepWindow,
    step_finished,
    step_metrics,
    step_target,
    tune,
)
from custom_components.ecl_modbus.core.mixer import (
    Sample,
    analyse,
    circuit_by_key,
)

# Zero-based addresses of circuit 1 (PNU - 1).
MIN_LIMIT = 11176
MAX_LIMIT = 11177
XP = 11183
TN = 11184
FLOW = 10203
TARGET = 11253
CURVE = 40.9


def _response(
    seconds: int, before: float, after: float, shape: Any, step_at: float = 0
) -> list[Sample]:
    return [
        Sample(
            t=float(t),
            flow=before + (after - before) * shape(t - step_at)
            if t >= step_at
            else before,
            target=after,
            opening=False,
            closing=False,
        )
        for t in range(seconds)
    ]


def _window(before: float = 40.0, after: float = 44.0) -> StepWindow:
    return StepWindow("up", 0.0, before, before, after, 1)


def _metrics(shape: Any, seconds: int = 1200) -> dict[str, Any]:
    return step_metrics(_window(), _response(seconds, 40, 44, shape))


def test_step_metrics_first_order() -> None:
    """A smooth first-order response: rise and settling, no overshoot."""
    metrics = _metrics(lambda t: 1 - math.exp(-t / 60))
    assert metrics["dead_time"] == 7
    assert metrics["t90"] == 139
    assert metrics["overshoot"] == 0
    assert metrics["oscillation"] is None
    assert step_finished(metrics, hold=180, timeout=1200)
    assert tune(metrics, 18, 240, 120, 1) == ("good", {})


def test_step_with_overshoot_raises_xp() -> None:
    """A strongly damped ringing response asks for more Xp and Tn."""
    metrics = _metrics(
        lambda t: 1 - math.exp(-t / 300) * math.cos(2 * math.pi * t / 400)
    )
    assert metrics["overshoot"] > 25
    code, changes = tune(metrics, 18, 240, 120, 1)
    assert code in ("overshoot_high", "oscillating")
    assert changes["xp"] > 18


def test_sustained_oscillation() -> None:
    """A step that leaves the flow swinging asks for a much higher Xp."""
    metrics = _metrics(lambda t: 1 - math.cos(2 * math.pi * t / 300) * 0.5, 1500)
    assert metrics["oscillation"]["cycles"] >= 3
    assert step_finished(metrics, hold=180, timeout=3000)
    code, changes = tune(metrics, 18, 240, 120, 1)
    assert code == "oscillating"
    assert changes == {"xp": 27, "tn": 300}


def test_slow_step_lowers_xp() -> None:
    """A response that never reaches 90 % lowers Xp; an offset also Tn."""
    slow = _metrics(lambda t: 0.7 * (1 - math.exp(-t / 100)))
    assert slow["t90"] is None
    assert tune(slow, 45, 489, 70, 1) == ("offset", {"xp": 40, "tn": 342})
    creeping = _metrics(lambda t: 1 - math.exp(-t / 400))
    assert creeping["rise"] > 300
    assert tune(creeping, 45, 489, 70, 1) == ("slow", {"xp": 36})
    assert tune(creeping, 5, 489, 70, 1) == ("limit_reached", {})


def test_step_target_respects_max_limit() -> None:
    """The raised minimum stays below the maximum flow temperature."""
    assert step_target(40.6, 4, 70) == (45, None)
    assert step_target(68, 4, 70) == (None, "above_max_limit")


def test_no_excitation_when_nothing_moves() -> None:
    """In the dead band without pulses the parameters cannot be judged."""
    samples = [Sample(float(t), 40.1, 40.0, False, False) for t in range(900)]
    advice = analyse(samples, {"xp": 18, "tn": 240, "runtime": 120, "nz": 1})
    assert [a["code"] for a in advice["advice"]] == ["no_excitation"]


@pytest.fixture
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run the calibration in fractions of a second."""
    monkeypatch.setattr(mixer_module, "INTERVAL", 0.005)
    monkeypatch.setattr(calibration_module, "BASELINE_SECONDS", 0.05)
    monkeypatch.setattr(calibration_module, "HOLD_SECONDS", 0.15)
    monkeypatch.setattr(calibration_module, "STEP_TIMEOUT", 4.0)
    monkeypatch.setattr(calibration_module, "MOVE_TIMEOUT", 1.0)
    monkeypatch.setattr(calibration_module, "TICK", 0.01)
    monkeypatch.setattr(calibration_module, "RESTORE_DELAY", 0.01)


@pytest.fixture
async def plant(patch_modbus) -> AsyncGenerator[dict[str, Any]]:
    """A mixing circuit: target follows the limit, flow follows the target.

    Below Xp 25 the loop rings (damping 0.2), from 25 on it is calm (0.9).
    """
    unit = patch_modbus
    unit.holding.update(
        {
            MIN_LIMIT: 22,
            MAX_LIMIT: 70,
            XP: 18,
            TN: 240,
            11185: 120,
            11186: 1,
            11188: 20,
            FLOW: round(CURVE * 100),
            TARGET: round(CURVE * 100),
        }
    )
    state = {"flow": CURVE, "speed": 0.0, "run": True}

    async def simulate() -> None:
        last = time.monotonic()
        while state["run"]:
            await asyncio.sleep(0.002)
            now = time.monotonic()
            dt = min(now - last, 0.01)
            last = now
            target = max(CURVE, float(unit.holding[MIN_LIMIT]))
            unit.holding[TARGET] = round(target * 100)
            zeta = 0.2 if unit.holding[XP] < 25 else 0.9
            omega = 25.0
            accel = (
                omega**2 * (target - state["flow"]) - 2 * zeta * omega * state["speed"]
            )
            state["speed"] += accel * dt
            state["flow"] += state["speed"] * dt
            unit.holding[FLOW] = round(state["flow"] * 100)

    task = asyncio.create_task(simulate())
    yield state
    state["run"] = False
    await task


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _start(
    hass: HomeAssistant, entry: MockConfigEntry, client: Any, **options: Any
) -> dict[str, Any]:
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_calibrate",
            "entry_id": entry.entry_id,
            "circuit": "circuit_1",
            **options,
        }
    )
    response = await client.receive_json()
    assert response["success"], response
    return response["result"]["calibration"]


async def _finish(entry: MockConfigEntry, timeout: float = 20) -> dict[str, Any]:
    sampler = entry.runtime_data.samplers["circuit_1"]
    deadline = time.monotonic() + timeout
    while sampler.calibration.running:
        assert time.monotonic() < deadline, sampler.calibration.as_dict()
        await asyncio.sleep(0.02)
    return sampler.calibration.as_dict()


async def test_calibration_tunes_and_restores(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Steps up and down, raises Xp until calm, ends with the old limit."""
    notes: list[str] = []
    monkeypatch.setattr(
        calibration_module.persistent_notification,
        "async_create",
        lambda hass, message, **kwargs: notes.append(message),
    )
    await _setup(hass, config_entry)
    writes: list[Any] = []
    patch_modbus.on_write(writes.append)
    client = await hass_ws_client(hass)
    started = await _start(hass, config_entry, client, step=4)
    assert started["status"] == "running"

    result = await _finish(config_entry)
    assert result["status"] == "done", result
    assert result["result"] == "converged"
    assert result["original"] == {"min_limit": 22, "xp": 18, "tn": 240}
    assert patch_modbus.holding[MIN_LIMIT] == 22
    assert patch_modbus.holding[XP] >= 25
    assert result["current"]["xp"] == patch_modbus.holding[XP]
    first = result["steps"][0]
    assert first["direction"] == "up"
    assert first["metrics"]["target_after"] == 45
    assert first["applied"]
    assert result["steps"][-1]["direction"] == "down"
    assert result["steps"][-1]["code"] == "good"
    assert len(writes) >= 4
    # Backup first, and the last result is kept.
    store = config_entry.runtime_data.calibration_store
    assert store.active is None
    assert store.last["circuit_1"]["result"] == "converged"
    snapshots = config_entry.runtime_data.parameters.snapshots
    assert snapshots[-1]["id"] == result["snapshot_id"]
    assert "Xp 18 →" in notes[-1]

    # The old Xp/Tn can be put back.
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_restore",
            "entry_id": config_entry.entry_id,
            "circuit": "circuit_1",
        }
    )
    response = await client.receive_json()
    assert response["success"], response
    assert patch_modbus.holding[XP] == 18
    assert patch_modbus.holding[TN] == 240


async def test_suggest_only_writes_just_the_limit(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Without tuning only the temporary limit is written and restored."""
    await _setup(hass, config_entry)
    writes: list[Any] = []
    patch_modbus.on_write(writes.append)
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client, suggest_only=True)
    result = await _finish(config_entry)
    assert result["status"] == "done", result
    assert result["result"] == "suggested"
    assert result["suggestion"]["xp"] > 18
    assert patch_modbus.holding[XP] == 18
    assert patch_modbus.holding[MIN_LIMIT] == 22
    assert len(result["steps"]) == 2
    assert len(writes) == 2


async def test_abort_restores_everything(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Stopping in the middle puts back the limit, Xp and Tn."""
    monkeypatch.setattr(calibration_module, "HOLD_SECONDS", 60.0)
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    sampler = config_entry.runtime_data.samplers["circuit_1"]
    deadline = time.monotonic() + 10
    while not (
        sampler.calibration.phase == "watch_up" or len(sampler.calibration.steps)
    ):
        assert time.monotonic() < deadline
        await asyncio.sleep(0.01)
    assert patch_modbus.holding[MIN_LIMIT] == 45
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_calibrate_abort",
            "entry_id": config_entry.entry_id,
            "circuit": "circuit_1",
        }
    )
    assert (await client.receive_json())["success"]
    result = await _finish(config_entry)
    assert result["status"] == "aborted"
    assert result["error"] == {"code": "user"}
    assert patch_modbus.holding[MIN_LIMIT] == 22
    assert patch_modbus.holding[XP] == 18
    assert patch_modbus.holding[TN] == 240


async def test_no_heat_demand_writes_nothing(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """With the pump off the run stops before any write."""
    patch_modbus.holding[4006] = 0
    await _setup(hass, config_entry)
    writes: list[Any] = []
    patch_modbus.on_write(writes.append)
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    result = await _finish(config_entry)
    assert result["status"] == "failed"
    assert result["error"] == {"code": "pump_off"}
    assert writes == []

    # Only one calibration at a time.
    sampler = config_entry.runtime_data.samplers["circuit_1"]
    sampler.calibration.status = "running"
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_calibrate",
            "entry_id": config_entry.entry_id,
            "circuit": "master",
        }
    )
    assert (await client.receive_json())["error"]["code"] == "busy"
    sampler.calibration.status = "failed"


async def test_interrupted_run_is_restored_at_setup(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_storage: dict[str, Any],
) -> None:
    """Original values stored by an unfinished run are written back."""
    patch_modbus.holding[MIN_LIMIT] = 45
    patch_modbus.holding[XP] = 30
    hass_storage[f"ecl_modbus.{config_entry.entry_id}.calibration"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"ecl_modbus.{config_entry.entry_id}.calibration",
        "data": {
            "active": {
                "circuit": "circuit_1",
                "started": 0,
                "restore": {"param_11177": 22, "param_11184": 18},
            },
            "last": {},
        },
    }
    await _setup(hass, config_entry)
    await hass.async_block_till_done()
    assert patch_modbus.holding[MIN_LIMIT] == 22
    assert patch_modbus.holding[XP] == 18
    store = config_entry.runtime_data.calibration_store
    assert store.active is None
    assert store.last["circuit_1"]["status"] == "interrupted"


def _entity(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    """Entity id of a register's own entity."""
    registry = er.async_get(hass)
    return next(
        e.entity_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if e.unique_id.endswith(key) and e.domain in ("number", "select")
    )


async def _call(hass: HomeAssistant, entity_id: str, value: float | str) -> None:
    domain = entity_id.partition(".")[0]
    service, field = {
        "number": ("set_value", "value"),
        "select": ("select_option", "option"),
    }[domain]
    await hass.services.async_call(
        domain, service, {"entity_id": entity_id, field: value}, blocking=True
    )


async def _until_watching(entry: MockConfigEntry) -> Any:
    calibration = entry.runtime_data.samplers["circuit_1"].calibration
    deadline = time.monotonic() + 10
    while calibration.phase != "watch_up":
        assert time.monotonic() < deadline, calibration.as_dict()
        await asyncio.sleep(0.005)
    return calibration


async def test_changes_wait_for_the_end(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Setpoints wait, the last one counts; parameters are refused."""
    monkeypatch.setattr(calibration_module, "HOLD_SECONDS", 60.0)
    await _setup(hass, config_entry)
    runtime = config_entry.runtime_data
    comfort = _entity(hass, config_entry, "circuit_1_comfort_setpoint")
    before = hass.states.get(comfort).state
    address = runtime.application.by_key("circuit_1_comfort_setpoint").address
    raw = patch_modbus.holding[address]
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    calibration = await _until_watching(config_entry)

    await _call(hass, comfort, 19.5)
    await _call(hass, comfort, 21.5)
    state = hass.states.get(comfort)
    assert (state.state, state.attributes["deferred_value"]) == (before, 21.5)
    assert patch_modbus.holding[address] == raw
    active = runtime.calibration_store.active
    assert active["deferred"]["circuit_1_comfort_setpoint"]["value"] == 21.5

    # A bad value fails at once, a control parameter is refused.
    with pytest.raises(HomeAssistantError):
        await runtime.coordinator.async_write(
            runtime.application.by_key("circuit_1_comfort_setpoint"), 999
        )
    for key in ("param_11184", "param_15184", "param_11177"):
        with pytest.raises(HomeAssistantError) as refused:
            await runtime.coordinator.async_write(runtime.application.by_key(key), 30)
        assert refused.value.translation_key == "calibration_running"
    assert calibration.running

    calibration.abort()
    result = await _finish(config_entry)
    await hass.async_block_till_done()
    assert result["deferred"] == {}
    assert result["deferred_failed"] == []
    assert patch_modbus.holding[MIN_LIMIT] == 22
    state = hass.states.get(comfort)
    assert float(state.state) == 21.5
    assert "deferred_value" not in state.attributes
    # Writes go through again.
    assert runtime.coordinator.hold is None
    await _call(hass, comfort, 20)
    assert float(hass.states.get(comfort).state) == 20


async def test_frost_protection_goes_through(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Frost protection stops the run and beats a mode that waited."""
    monkeypatch.setattr(calibration_module, "HOLD_SECONDS", 60.0)
    await _setup(hass, config_entry)
    mode = _entity(hass, config_entry, "circuit_1_mode")
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    await _until_watching(config_entry)
    await _call(hass, mode, "comfort")
    assert hass.states.get(mode).attributes["deferred_value"] == "comfort"
    await _call(hass, mode, "frost_protection")
    assert hass.states.get(mode).state == "frost_protection"
    result = await _finish(config_entry)
    assert result["error"] == {"code": "mode", "mode": "frost_protection"}
    assert patch_modbus.holding[MIN_LIMIT] == 22
    assert hass.states.get(mode).state == "frost_protection"


@pytest.mark.parametrize(("age", "written"), [(60, True), (7200, False)])
async def test_waiting_changes_survive_a_restart(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_storage: dict[str, Any],
    age: int,
    written: bool,
) -> None:
    """A recent change is written after the restore, an old one dropped."""
    patch_modbus.holding[MIN_LIMIT] = 45
    hass_storage[f"ecl_modbus.{config_entry.entry_id}.calibration"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"ecl_modbus.{config_entry.entry_id}.calibration",
        "data": {
            "active": {
                "circuit": "circuit_1",
                "started": 0,
                "restore": {"param_11177": 22},
                "deferred": {
                    "circuit_1_comfort_setpoint": {
                        "value": 23.5,
                        "time": time.time() - age,
                    }
                },
            },
            "last": {},
        },
    }
    await _setup(hass, config_entry)
    await hass.async_block_till_done()
    assert patch_modbus.holding[MIN_LIMIT] == 22
    data = config_entry.runtime_data.coordinator.data
    assert (data["circuit_1_comfort_setpoint"] == 23.5) is written
    assert config_entry.runtime_data.calibration_store.active is None


async def test_writes_are_marked_in_a_measurement(
    hass: HomeAssistant, config_entry: MockConfigEntry, patch_modbus, plant, fast
) -> None:
    """A measurement blocks nothing but shows what was changed."""
    await _setup(hass, config_entry)
    comfort = _entity(hass, config_entry, "circuit_1_comfort_setpoint")
    runtime = config_entry.runtime_data
    sampler = mixer_module.MixerSampler(hass, config_entry, circuit_by_key("circuit_1"))
    runtime.samplers["circuit_1"] = sampler
    messages: list[dict[str, Any]] = []
    remove = sampler.add_listener(messages.append)
    await _call(hass, comfort, 21.5)
    assert float(hass.states.get(comfort).state) == 21.5
    mark = next(m["mark"] for m in messages if m["type"] == "mark")
    assert (mark["key"], mark["value"]) == ("circuit_1_comfort_setpoint", 21.5)
    assert sampler.state()["marks"] == [mark]
    remove()


async def test_disabling_restores_first(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An entry that unloads during a run leaves no raised limit behind."""
    monkeypatch.setattr(calibration_module, "HOLD_SECONDS", 60.0)
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    calibration = await _until_watching(config_entry)
    assert patch_modbus.holding[MIN_LIMIT] == 45

    # Changing the registers would reload the entry: refused.
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/set_registers",
            "entry_id": config_entry.entry_id,
            "registers": ["outdoor_temperature"],
        }
    )
    assert (await client.receive_json())["error"]["code"] == "busy"
    assert calibration.running

    store = config_entry.runtime_data.calibration_store
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert patch_modbus.holding[MIN_LIMIT] == 22
    assert patch_modbus.holding[XP] == 18
    assert calibration.error == {"code": "unload"}
    assert store.active is None


async def test_unload_without_controller_keeps_the_values(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If the restore fails, the next setup still knows the old values."""
    monkeypatch.setattr(calibration_module, "HOLD_SECONDS", 60.0)
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    await _until_watching(config_entry)
    runtime = config_entry.runtime_data

    async def fail(*args: Any, **kwargs: Any) -> None:
        raise HomeAssistantError("offline")

    monkeypatch.setattr(runtime.coordinator, "async_write", fail)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert runtime.calibration_store.active["restore"]["param_11177"] == 22
    assert patch_modbus.holding[MIN_LIMIT] == 45
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=False)
    deadline = time.monotonic() + 5
    while patch_modbus.holding[MIN_LIMIT] != 22:
        assert time.monotonic() < deadline
        await asyncio.sleep(0.01)


async def test_removal_names_values_not_restored(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a controller to write to, the user gets the original values."""
    notes: list[str] = []
    monkeypatch.setattr(
        calibration_module.persistent_notification,
        "async_create",
        lambda hass, message, **kwargs: notes.append(message),
    )
    key = f"ecl_modbus.{config_entry.entry_id}.calibration"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "active": {
                "circuit": "circuit_1",
                "started": 0,
                "restore": {"param_11177": 22},
            },
            "last": {},
        },
    }
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_remove(config_entry.entry_id)
    assert "(11177) = 22" in notes[0]
    assert key not in hass_storage


async def test_target_moving_before_the_first_step(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    plant,
    fast,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A target that keeps moving ends the run before anything is written."""
    monkeypatch.setattr(calibration_module, "BASELINE_SECONDS", 0.5)
    await _setup(hass, config_entry)
    writes: list[Any] = []
    patch_modbus.on_write(writes.append)
    client = await hass_ws_client(hass)
    await _start(hass, config_entry, client)
    calibration = config_entry.runtime_data.samplers["circuit_1"].calibration
    level = 23
    while calibration.running:
        # The plant's target follows its limit, as if the heat curve rose.
        level = 45 if level != 45 else 60
        patch_modbus.holding[MIN_LIMIT] = level
        await asyncio.sleep(0.1)
    assert calibration.error["code"] == "target_changed"
    assert calibration.steps == []
    assert writes == []


async def test_hot_water_charge_stops_the_master_run(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The master has no pump of its own: the hot water pump shows a charge."""
    patch_modbus.holding[4009] = 1
    await _setup(hass, config_entry)
    writes: list[Any] = []
    patch_modbus.on_write(writes.append)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "ecl_modbus/mixer_calibrate",
            "entry_id": config_entry.entry_id,
            "circuit": "master",
        }
    )
    await client.receive_json()
    calibration = config_entry.runtime_data.samplers["master"].calibration
    deadline = time.monotonic() + 10
    while calibration.running:
        assert time.monotonic() < deadline, calibration.as_dict()
        await asyncio.sleep(0.01)
    assert calibration.error == {"code": "dhw_charging"}
    assert writes == []
