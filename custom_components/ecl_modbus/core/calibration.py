"""Automatic calibration of a mixing circuit: judge setpoint steps, tune Xp/Tn.

Pure functions. The orchestration (writing the temporary flow limit, waiting,
restoring) lives in ``calibration.py`` of the integration.

Method: the flow target is stepped by raising the circuit's minimum flow
temperature above the heat-curve target (and lowering it back). The closed
loop response to each step gives dead time, rise time, overshoot, settling
and any oscillation. Simple rules then adjust Xp and Tn, in the direction the
Danfoss manual gives (pp. 94-96: higher Xp or Tn = more stable but slower;
too slow = about 10 % less Xp).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean
from typing import Any

from .mixer import LIMITS, Sample, oscillation

DEFAULT_STEP = 4
"""Default step of the flow target in K."""
STEP_RANGE = (2, 8)
SENSOR_MARGIN = 0.3
"""Added to half the neutral zone: the band the flow must settle in."""
MAX_STEPS = 4
"""Up, down, up, down: an even number, so the last step restores the limit."""


@dataclass(frozen=True)
class StepWindow:
    """What is known about one step when it is judged."""

    direction: str  # "up" or "down"
    t_step: float
    flow_before: float
    target_before: float
    target_after: float
    nz: float


def band(nz: float) -> float:
    """Half width of the band around the target the flow must settle in."""
    return nz / 2 + SENSOR_MARGIN


def step_metrics(window: StepWindow, samples: Sequence[Sample]) -> dict[str, Any]:
    """Figures of the response to one step (times in s from the step)."""
    data = [
        s
        for s in samples
        if s.t >= window.t_step and s.flow is not None and s.target is not None
    ]
    delta = window.target_after - window.flow_before
    width = band(window.nz)
    result: dict[str, Any] = {
        "direction": window.direction,
        "target_before": round(window.target_before, 1),
        "target_after": round(window.target_after, 1),
        "flow_before": round(window.flow_before, 1),
        "duration": round(data[-1].t - window.t_step) if data else 0,
        "dead_time": None,
        "t90": None,
        "rise": None,
        "overshoot": 0,
        "settled": None,
        "offset": None,
        "oscillation": None,
        "pulses": 0,
    }
    if not data or abs(delta) < 0.5:
        return result
    t10 = t90 = None
    peak = 0.0
    last_out: float | None = None
    pulses = 0
    previous_on = False
    for s in data:
        y = (s.flow - window.flow_before) / delta  # type: ignore[operator]
        elapsed = s.t - window.t_step
        if t10 is None and y >= 0.1:
            t10 = elapsed
        if t90 is None and y >= 0.9:
            t90 = elapsed
        peak = max(peak, y)
        if abs(s.flow - window.target_after) > width:  # type: ignore[operator]
            last_out = elapsed
        on = bool(s.opening or s.closing)
        if on and not previous_on:
            pulses += 1
        previous_on = on
    result["dead_time"] = round(t10) if t10 is not None else None
    result["t90"] = round(t90) if t90 is not None else None
    if t10 is not None and t90 is not None:
        result["rise"] = round(t90 - t10)
    result["overshoot"] = round(max(0.0, peak - 1) * 100)
    duration = data[-1].t - window.t_step
    if t90 is not None:
        settled_at = 0.0 if last_out is None else last_out
        result["settled"] = round(settled_at)
        result["settled_for"] = round(duration - settled_at)
    tail = [s.flow - window.target_after for s in data if s.t >= data[-1].t - 120]  # type: ignore[operator]
    result["offset"] = round(fmean(tail), 2)
    start = window.t_step + (t90 if t90 is not None else 0)
    after = [s for s in data if s.t >= start]
    if len(after) > 2:
        result["oscillation"] = oscillation(
            [s.t for s in after],
            [s.flow - window.target_after for s in after],  # type: ignore[operator]
            width,
        )
    result["pulses"] = pulses
    return result


def step_finished(metrics: dict[str, Any], hold: float, timeout: float) -> bool:
    """Whether the response to a step has been watched long enough."""
    if metrics["duration"] >= timeout:
        return True
    osc = metrics["oscillation"]
    if osc and osc["cycles"] >= 3:
        return True
    return metrics["t90"] is not None and metrics.get("settled_for", 0) >= hold


def _clamp(name: str, value: float) -> int:
    low, high = LIMITS[name]
    return int(min(high, max(low, round(value))))


def tune(
    metrics: dict[str, Any], xp: float, tn: float, runtime: float, nz: float
) -> tuple[str, dict[str, int]]:
    """Verdict of one step and the Xp/Tn to use next (empty: keep them)."""
    width = band(nz)
    osc = metrics["oscillation"]
    overshoot = metrics["overshoot"]
    suggest: dict[str, float]
    if osc and osc["cycles"] >= 2 and osc["amplitude"] > width:
        code = "oscillating"
        suggest = {"xp": xp * 1.5, "tn": max(tn * 1.2, osc["period"])}
    elif overshoot > 25:
        code = "overshoot_high"
        suggest = {"xp": xp * 1.3, "tn": tn * 1.2}
    elif overshoot > 10:
        code = "overshoot"
        suggest = {"xp": xp * 1.15}
    elif metrics["t90"] is None:
        offset = metrics["offset"]
        if offset is not None and abs(offset) > width:
            code = "offset"
            suggest = {"xp": xp * 0.9, "tn": tn * 0.7}
        else:
            code = "slow"
            suggest = {"xp": xp * 0.8}
    elif metrics["rise"] is not None and metrics["rise"] > max(300, 2 * runtime):
        code = "slow"
        suggest = {"xp": xp * 0.8}
    else:
        return "good", {}
    current = {"xp": xp, "tn": tn}
    changes = {
        name: _clamp(name, value)
        for name, value in suggest.items()
        if _clamp(name, value) != round(current[name])
    }
    if not changes:
        return "limit_reached", {}
    return code, changes


def step_target(
    target: float, step: float, max_limit: float | None
) -> tuple[int | None, str | None]:
    """The minimum flow temperature for an upward step, or why there is none."""
    wanted = round(target + step)
    if max_limit is not None and wanted > max_limit - 1:
        return None, "above_max_limit"
    return wanted, None
