"""Automatic calibration of a mixing circuit.

Started only by the user (panel, after a confirmation). It:

1. reads Xp, Tn, run time, Nz and the flow limits, checks that the circuit
   draws heat (pump on, no hot water priority, not manual or frost mode) and
   backs up every parameter;
2. stores the original values in ``.storage`` before it writes anything, so
   an interrupted run (restart, reload) is restored at the next setup;
3. watches the flow for a baseline, then steps the flow target by raising
   the minimum flow temperature above it, watches the response, adjusts Xp
   and Tn (``core/calibration.py``), steps back by restoring the minimum
   flow temperature, watches again and adjusts again; at most four steps,
   the last one always restores the limit;
4. ends with the minimum flow temperature as it was. On abort or failure Xp
   and Tn go back to their original values as well; on success they keep
   the tuned values (the panel offers to restore the old ones).

Settings that others change meanwhile (automations, other integrations, the
user) are kept and written after step 4, or refused; see
``core/write_hold.py``. Changes made at the controller itself cannot be held;
the checks during the run have to notice those.

In "suggest only" mode Xp and Tn are never written; only the temporary flow
limit is.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
import copy
import time
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_APPLICATION, DOMAIN, LOGGER
from .core.applications import APPLICATIONS
from .core.calibration import (
    MAX_STEPS,
    StepWindow,
    step_finished,
    step_metrics,
    step_target,
    tune,
)
from .core.mixer import MixerCircuit, Sample
from .core.write_hold import MAX_AGE, MODE, WriteHold, mode_is_immediate

if TYPE_CHECKING:
    from .coordinator import EclConfigEntry
    from .mixer import MixerSampler

BASELINE_SECONDS = 120.0
BASELINE_ATTEMPTS = 3
"""How often the baseline starts again because the target moved."""
HOLD_SECONDS = 180.0
"""The flow must stay in the band this long for a step to count as settled."""
STEP_TIMEOUT = 1200.0
MOVE_TIMEOUT = 90.0
"""Time the flow target has to follow a new limit."""
TARGET_TOLERANCE = 1.5
"""Larger drift of the target during a step means something else changed it."""
TICK = 1.0
RESTORE_ATTEMPTS = 3
RESTORE_DELAY = 5.0
UNLOAD_TIMEOUT = 20.0
"""Time a run has to restore the controller before the entry unloads."""
OK_MODES = ("scheduled", "comfort", "setback")


class Aborted(Exception):
    """The run stops; ``code`` says why."""

    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


class CalibrationStore:
    """Original values of a running calibration and the last results."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Set up the store."""
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry_id}.calibration"
        )
        self.active: dict[str, Any] | None = None
        self.last: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        """Load the stored state."""
        data = await self._store.async_load() or {}
        self.active = data.get("active")
        self.last = data.get("last", {})

    async def async_remove(self) -> None:
        """Delete the stored state."""
        await self._store.async_remove()

    async def async_save(self) -> None:
        """Save now: the original values must survive a crash."""
        # A copy: kept changes may arrive while the file is written.
        await self._store.async_save(
            copy.deepcopy({"active": self.active, "last": self.last})
        )


class Calibration:
    """One automatic calibration run of one circuit."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: EclConfigEntry,
        sampler: MixerSampler,
        *,
        step: float,
        suggest_only: bool,
    ) -> None:
        """Set up the run; ``start`` begins it."""
        self.hass = hass
        self.entry = entry
        self.sampler = sampler
        self.circuit: MixerCircuit = sampler.circuit
        self.step = step
        self.suggest_only = suggest_only
        self.status = "running"
        self.phase = "prepare"
        self.phase_params: dict[str, Any] = {}
        self.started = time.time()
        self.finished: float | None = None
        self.original: dict[str, float] = {}
        self.current: dict[str, float] = {}
        self.steps: list[dict[str, Any]] = []
        self.live: dict[str, Any] | None = None
        self.events: list[dict[str, Any]] = []
        self.result: str | None = None
        self.suggestion: dict[str, int] = {}
        self.error: dict[str, Any] | None = None
        self.restore_failed: list[str] = []
        self.hold = WriteHold()
        self.deferred_failed: list[str] = []
        self.snapshot_id: str | None = None
        self._abort = asyncio.Event()
        self._unloading = False
        self._min_written = False
        self._remove_listener: Callable[[], None] | None = None
        self._task: asyncio.Task[None] | None = None

    @property
    def running(self) -> bool:
        """Whether the run is still going."""
        return self.status == "running"

    def as_dict(self) -> dict[str, Any]:
        """State for the panel."""
        return {
            "circuit": self.circuit.key,
            "status": self.status,
            "phase": self.phase,
            "phase_params": self.phase_params,
            "step": self.step,
            "suggest_only": self.suggest_only,
            "started": self.started,
            "finished": self.finished,
            "original": self.original,
            "current": self.current,
            "steps": self.steps,
            "live": self.live,
            "events": self.events,
            "result": self.result,
            "suggestion": self.suggestion,
            "error": self.error,
            "restore_failed": self.restore_failed,
            "deferred": {k: d.value for k, d in self.hold.deferred.items()},
            "deferred_failed": self.deferred_failed,
            "snapshot_id": self.snapshot_id,
        }

    @callback
    def start(self) -> None:
        """Begin the run in the background."""
        coordinator = self.entry.runtime_data.coordinator
        coordinator.hold = self.hold
        coordinator.hold_changed = self._hold_changed
        self._remove_listener = self.sampler.add_listener(
            lambda message: None, keep_alive=True
        )
        self._task = self.entry.async_create_background_task(
            self.hass,
            self._run(),
            f"ecl_modbus calibration {self.circuit.key}",
            eager_start=False,
        )
        self._publish()

    @callback
    def abort(self) -> None:
        """Ask the run to stop; it restores the original values."""
        self._abort.set()

    async def async_stop(self) -> None:
        """Stop because the entry unloads; wait until the values are restored."""
        self._unloading = True
        self._abort.set()
        if self._task is not None:
            await asyncio.wait({self._task}, timeout=UNLOAD_TIMEOUT)

    # Helpers

    def _publish(self) -> None:
        self.sampler.broadcast({"type": "calibration", "calibration": self.as_dict()})

    def _set_phase(self, phase: str, **params: Any) -> None:
        self.phase = phase
        self.phase_params = params
        self._publish()

    def _event(self, label: str) -> None:
        self.events.append({"t": round(time.time(), 1), "label": label})

    def _register(self, name: str) -> Any:
        key = {
            "min_limit": self.circuit.min_limit,
            "max_limit": self.circuit.max_limit,
            **self.circuit.parameter_keys,
        }[name]
        return self.entry.runtime_data.application.by_key(key)

    def _valid(self, seconds: float) -> list[Sample]:
        newest = time.time() - seconds
        return [
            s
            for s in self.sampler.samples
            if s.t >= newest and s.flow is not None and s.target is not None
        ]

    def _latest_target(self) -> float:
        valid = self._valid(30)
        if not valid:
            raise Aborted("no_readings")
        return valid[-1].target  # type: ignore[return-value]

    def _mean_flow(self, seconds: float) -> float:
        valid = self._valid(seconds)
        if not valid:
            raise Aborted("no_readings")
        return sum(s.flow for s in valid) / len(valid)  # type: ignore[misc]

    def _check_conditions(self) -> None:
        data = self.entry.runtime_data.coordinator.data or {}
        if self.circuit.pump and data.get(self.circuit.pump) is False:
            raise Aborted("pump_off")
        if self.circuit.dhw_priority and data.get(self.circuit.dhw_priority):
            raise Aborted("dhw_priority")
        mode = data.get(self.circuit.mode) if self.circuit.mode else None
        if mode is not None and mode not in OK_MODES:
            raise Aborted("mode", mode=mode)

    async def _wait(self, seconds: float) -> None:
        """Wait, checking for abort, readings and conditions every tick."""
        deadline = time.monotonic() + seconds
        while True:
            if self._abort.is_set():
                raise Aborted("unload" if self._unloading else "user")
            if not self.sampler.running:
                raise Aborted("no_readings")
            self._check_conditions()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._abort.wait(), min(TICK, remaining))

    async def _write(self, name: str, value: float) -> None:
        await self.entry.runtime_data.coordinator.async_write(
            self._register(name), value, bypass_hold=True, mark=False
        )
        if name == "min_limit":
            self._min_written = True
        self.current[name] = value
        LOGGER.info("Calibration of %s: %s = %s", self.circuit.key, name, value)

    # The run

    async def _run(self) -> None:
        try:
            await self._run_held()
        finally:
            self._release()

    @callback
    def _release(self) -> None:
        """Let writes through again."""
        coordinator = self.entry.runtime_data.coordinator
        if coordinator.hold is self.hold:
            coordinator.hold = None
            coordinator.hold_changed = None

    async def _hold_changed(self) -> None:
        """Keep the waiting changes safe from a restart."""
        store = self.entry.runtime_data.calibration_store
        if store.active is not None:
            store.active["deferred"] = self.hold.as_dict()
            await store.async_save()
        self._publish()

    async def _apply_deferred(self) -> None:
        """Write the changes that waited, then let writes through again."""
        coordinator = self.entry.runtime_data.coordinator
        deferred = self.hold.deferred
        while deferred:
            key, kept = next(iter(deferred.items()))
            attempt = 0
            # Stop as soon as a newer change took the place of this one.
            while deferred.get(key) is kept:
                if key == MODE and mode_is_immediate(coordinator.data or {}):
                    # Frost protection or manual mode was set meanwhile.
                    del deferred[key]
                    break
                attempt += 1
                try:
                    await coordinator.async_write(
                        self.entry.runtime_data.application.by_key(key),
                        kept.value,
                        bypass_hold=True,
                    )
                except HomeAssistantError as err:
                    LOGGER.warning("Writing the kept %s failed (%s)", key, err)
                    if attempt < RESTORE_ATTEMPTS:
                        await asyncio.sleep(RESTORE_DELAY)
                        continue
                    if deferred.get(key) is kept:
                        self.deferred_failed.append(key)
                if deferred.get(key) is kept:
                    del deferred[key]
        self._release()
        coordinator.async_update_listeners()

    async def _run_held(self) -> None:
        store: CalibrationStore = self.entry.runtime_data.calibration_store
        try:
            await self._prepare(store)
            await self._baseline()
            await self._steps()
            self.status = "done"
        except Aborted as err:
            self.status = "aborted" if err.code == "user" else "failed"
            self.error = {"code": err.code, **err.params}
        except HomeAssistantError as err:
            self.status = "failed"
            self.error = {"code": "write_failed", "message": str(err)}
        except asyncio.CancelledError:
            # The entry unloads: the stored original values are restored at
            # the next setup.
            self.status = "interrupted"
            self._cleanup()
            raise
        self.live = None
        await self._restore()
        if self._unloading and self.restore_failed:
            # Keep the stored original values: the next setup tries again.
            self.status = "interrupted"
            self._cleanup()
            return
        await self._apply_deferred()
        self.finished = time.time()
        self.phase = "finished"
        self.phase_params = {}
        store.active = None
        store.last[self.circuit.key] = self.as_dict()
        await store.async_save()
        self._cleanup()
        self._publish()
        await self._notify()

    def _cleanup(self) -> None:
        if self._remove_listener is not None:
            self._remove_listener()
            self._remove_listener = None

    async def _prepare(self, store: CalibrationStore) -> None:
        self._set_phase("prepare")
        self._check_conditions()
        names = ("xp", "tn", "runtime", "nz", "min_limit", "max_limit")
        registers = tuple(self._register(n) for n in names)
        values = await self.entry.runtime_data.coordinator.async_read_parameters(
            registers
        )
        read = {n: values.get(r.key) for n, r in zip(names, registers, strict=True)}
        missing = [n for n, v in read.items() if v is None]
        if missing:
            raise Aborted("parameters_unreadable", names=", ".join(missing))
        self.current = dict(read)
        self.original = {n: read[n] for n in ("min_limit", "xp", "tn")}
        snapshot = await self.entry.runtime_data.parameters.async_create(
            self.entry.runtime_data.coordinator
        )
        self.snapshot_id = snapshot["id"]
        store.active = {
            "circuit": self.circuit.key,
            "started": self.started,
            "restore": {self._register(n).key: v for n, v in self.original.items()},
            "deferred": self.hold.as_dict(),
        }
        await store.async_save()

    async def _baseline(self) -> None:
        self._set_phase("baseline", seconds=round(BASELINE_SECONDS))
        for _ in range(BASELINE_ATTEMPTS):
            if await self._target_held(BASELINE_SECONDS):
                return
        raise Aborted("target_changed", target=round(self._latest_target(), 1))

    async def _target_held(self, seconds: float) -> bool:
        """Wait; False as soon as the flow target moves away."""
        deadline = time.monotonic() + seconds
        reference: float | None = None
        while time.monotonic() < deadline:
            await self._wait(min(TICK, max(0, deadline - time.monotonic())))
            if not (valid := self._valid(30)):
                continue
            target: float = valid[-1].target  # type: ignore[assignment]
            if reference is None:
                reference = target
            if abs(target - reference) > TARGET_TOLERANCE:
                return False
        self._latest_target()
        return True

    async def _steps(self) -> None:
        for index in range(MAX_STEPS):
            up = index % 2 == 0
            target_before = self._latest_target()
            if up:
                value, why = step_target(
                    target_before, self.step, self.current["max_limit"]
                )
                if value is None:
                    raise Aborted(why or "above_max_limit")
            else:
                value = self.original["min_limit"]
            flow_before = self._mean_flow(30)
            direction = "up" if up else "down"
            self._set_phase(f"step_{direction}", index=index + 1, limit=value)
            t_step = time.time()
            await self._write("min_limit", value)
            self._event(f"Min {value:g} °C")
            target_after = await self._await_target_move(target_before, up)
            window = StepWindow(
                direction=direction,
                t_step=t_step,
                flow_before=flow_before,
                target_before=target_before,
                target_after=target_after,
                nz=self.current["nz"],
            )
            self._set_phase(
                f"watch_{direction}", index=index + 1, target=round(target_after, 1)
            )
            metrics = await self._watch(window)
            code, changes = tune(
                metrics,
                self.current["xp"],
                self.current["tn"],
                self.current["runtime"],
                self.current["nz"],
            )
            last = index == MAX_STEPS - 1
            record = {
                "index": index + 1,
                "direction": direction,
                "metrics": metrics,
                "code": code,
                "xp": self.current["xp"],
                "tn": self.current["tn"],
                "changes": changes,
                "applied": False,
            }
            self.steps.append(record)
            self.live = None
            if changes and not self.suggest_only and not last:
                self._set_phase("tune", **changes)
                for name, new in changes.items():
                    await self._write(name, new)
                    self._event(f"{'Xp' if name == 'xp' else 'Tn'} {new}")
                record["applied"] = True
            if changes and (self.suggest_only or last):
                self.suggestion = {**self.suggestion, **changes}
            self._publish()
            if not up and (code in ("good", "limit_reached") or self.suggest_only):
                break
        final = self.steps[-1]
        if self.suggest_only:
            self.result = "suggested" if self.suggestion else "good"
        elif final["code"] in ("good", "limit_reached"):
            self.result = "converged" if final["code"] == "good" else "limit_reached"
        else:
            self.result = "not_converged"

    async def _await_target_move(self, before: float, up: bool) -> float:
        """Wait until the flow target followed the new limit."""
        deadline = time.monotonic() + MOVE_TIMEOUT
        while time.monotonic() < deadline:
            await self._wait(TICK)
            target = self._latest_target()
            moved = target - before if up else before - target
            if moved >= self.step / 2:
                # Let the target settle on its new value for a moment.
                await self._wait(TICK)
                return self._latest_target()
        raise Aborted("target_not_moved")

    async def _watch(self, window: StepWindow) -> dict[str, Any]:
        """Watch the response until it settled, oscillates or times out."""
        ticks = 0
        while True:
            await self._wait(TICK)
            target = self._latest_target()
            if abs(target - window.target_after) > TARGET_TOLERANCE:
                raise Aborted("target_changed", target=round(target, 1))
            metrics = step_metrics(
                window, [s for s in self.sampler.samples if s.t >= window.t_step]
            )
            self.live = metrics
            ticks += 1
            if ticks % 5 == 0:
                self._publish()
            if step_finished(metrics, HOLD_SECONDS, STEP_TIMEOUT):
                return metrics

    async def _restore(self) -> None:
        """Bring back the limit, and on failure Xp and Tn as well."""
        wanted: dict[str, float] = {}
        if (
            self._min_written
            and self.current.get("min_limit") != self.original["min_limit"]
        ):
            wanted["min_limit"] = self.original["min_limit"]
        if self.status != "done":
            for name in ("xp", "tn"):
                if (
                    name in self.original
                    and self.current.get(name) != self.original[name]
                ):
                    wanted[name] = self.original[name]
        if not wanted:
            return
        self._set_phase("restore")
        for name, value in wanted.items():
            for attempt in range(RESTORE_ATTEMPTS):
                try:
                    await self._write(name, value)
                    break
                except HomeAssistantError as err:
                    LOGGER.warning(
                        "Calibration of %s: restoring %s failed (%s)",
                        self.circuit.key,
                        name,
                        err,
                    )
                    if attempt + 1 < RESTORE_ATTEMPTS:
                        await asyncio.sleep(RESTORE_DELAY)
            else:
                self.restore_failed.append(name)
        if "min_limit" in wanted and "min_limit" not in self.restore_failed:
            self._event(f"Min {self.original['min_limit']:g} °C")

    async def _notify(self) -> None:
        if self.restore_failed:
            key = "calibration_restore_failed"
        elif self.status == "done" and self.suggest_only:
            key = "calibration_suggested"
        else:
            key = f"calibration_{self.status}"
        await async_notify(
            self.hass,
            self.entry,
            key,
            {
                "circuit": self.circuit.key,
                "xp": _number(self.current.get("xp")),
                "tn": _number(self.current.get("tn")),
                "xp_before": _number(self.original.get("xp")),
                "tn_before": _number(self.original.get("tn")),
                "error": (self.error or {}).get("code", ""),
                "names": ", ".join(self.restore_failed),
            },
            deferred_failed=self.deferred_failed,
        )


def _number(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:g}"


async def async_notify(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    key: str,
    params: dict[str, str],
    *,
    deferred_failed: list[str] | None = None,
) -> None:
    """Persistent notification from the ``exceptions`` translations."""
    translations = await async_get_translations(
        hass, hass.config.language, "exceptions", [DOMAIN]
    )

    def text(name: str, default: str) -> str:
        return translations.get(
            f"component.{DOMAIN}.exceptions.{name}.message", default
        )

    message = text(key, key)
    params = dict(params)
    if "circuit" in params:
        params["circuit"] = text(f"circuit_{params['circuit']}", params["circuit"])
    if params.get("error"):
        params["error"] = text(f"calibration_error_{params['error']}", params["error"])
    for name, value in params.items():
        message = message.replace(f"{{{name}}}", value)
    if deferred_failed:
        names = await async_get_translations(
            hass, hass.config.language, "entity", [DOMAIN]
        )
        by_key = entry.runtime_data.application.by_key
        listed = ", ".join(
            names.get(f"component.{DOMAIN}.entity.{by_key(k).kind.value}.{k}.name", k)
            for k in deferred_failed
        )
        extra = text("calibration_deferred_failed", "calibration_deferred_failed")
        message = f"{message}\n\n{extra.replace('{names}', listed)}"
    persistent_notification.async_create(
        hass,
        message,
        title=entry.title,
        notification_id=f"{DOMAIN}_{entry.entry_id}_calibration",
    )


async def async_stop_calibrations(entry: EclConfigEntry) -> None:
    """End running calibrations before the entry unloads."""
    for sampler in entry.runtime_data.samplers.values():
        if sampler.calibration is not None and sampler.calibration.running:
            await sampler.calibration.async_stop()


async def async_notify_not_restored(
    hass: HomeAssistant, entry: EclConfigEntry, active: dict[str, Any]
) -> None:
    """Name the original values a removed entry could not write back."""
    application = APPLICATIONS.get(entry.data[CONF_APPLICATION])
    registers = application.registers if application else ()
    names = {r.key: r.name or r.key for r in registers}
    await async_notify(
        hass,
        entry,
        "calibration_restore_failed",
        {
            "circuit": active["circuit"],
            "names": ", ".join(
                f"{names.get(key, key)} = {value:g}"
                for key, value in active["restore"].items()
            ),
        },
    )


async def async_restore_interrupted(hass: HomeAssistant, entry: EclConfigEntry) -> None:
    """Write back the original values of a run that did not finish."""
    store = entry.runtime_data.calibration_store
    active = store.active
    if not active:
        return
    application = entry.runtime_data.application
    coordinator = entry.runtime_data.coordinator
    failed: list[str] = []
    for key, value in active["restore"].items():
        try:
            await coordinator.async_write(application.by_key(key), value)
        except (HomeAssistantError, KeyError) as err:
            LOGGER.warning(
                "Restoring %s after an interrupted calibration: %s", key, err
            )
            failed.append(key)
    # Changes that waited for the end of the run, unless they are outdated.
    deferred_failed: list[str] = []
    for key, kept in active.get("deferred", {}).items():
        if time.time() - kept["time"] > MAX_AGE or (
            key == MODE and mode_is_immediate(coordinator.data or {})
        ):
            LOGGER.warning("Dropped the kept change %s = %s", key, kept["value"])
            continue
        try:
            await coordinator.async_write(application.by_key(key), kept["value"])
        except (HomeAssistantError, KeyError) as err:
            LOGGER.warning("Writing the kept %s failed: %s", key, err)
            deferred_failed.append(key)
    LOGGER.warning(
        "Calibration of %s was interrupted; original values restored%s",
        active["circuit"],
        f" except {', '.join(failed)}" if failed else "",
    )
    store.last[active["circuit"]] = {
        "circuit": active["circuit"],
        "status": "interrupted",
        "started": active["started"],
        "finished": time.time(),
        "restore_failed": failed,
        "steps": [],
        "events": [],
    }
    if failed:
        active.pop("deferred", None)  # done with, only the restore is tried again
    else:
        store.active = None
    await store.async_save()
    await async_notify(
        hass,
        entry,
        "calibration_restore_failed" if failed else "calibration_interrupted",
        {"circuit": active["circuit"], "names": ", ".join(failed)},
        deferred_failed=deferred_failed,
    )
