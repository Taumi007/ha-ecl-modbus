"""Mixer workshop: judge how well a motorised valve circuit holds its flow.

Pure functions over 1-second samples of flow temperature, flow target and the
two valve relays. Everything here only reads; suggested parameter values are
shown to the user, who decides whether to write them.

The rules follow the Danfoss operating guide for the ECL Comfort 310, P330
(AQ120086463710de-000601), pages 94-96: a higher Xp or Tn makes the control
slower but more stable; the neutral zone Nz lies symmetrically around the
flow target; for fine tuning, Tn = 0.85 x critical period and
Xp = 2.2 x the critical proportional band, then about 10 % less Xp if the
response is too slow.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import itertools
import math
from statistics import median
from typing import Any

MIN_PULSE_MS = 20
"""One step of "Min. Stellimpuls" is 20 ms (manual p. 95)."""

MIN_ANALYSIS_SECONDS = 600
"""Recommendations need at least ten minutes of samples."""

MAX_GAP_SECONDS = 5.0
"""A longer gap between samples is not counted as relay on-time."""


@dataclass(frozen=True)
class MixerCircuit:
    """Registers of one mixing circuit."""

    key: str
    flow: str
    target: str
    opening: str
    closing: str
    xp: str
    tn: str
    runtime: str
    nz: str
    min_pulse: str
    min_limit: str
    """Minimum flow temperature: raised above the target for a step."""
    max_limit: str
    pump: str | None = None
    dhw_pump: str | None = None
    """Runs while the tank charges, which disturbs the circuit."""
    mode: str | None = None

    @property
    def sample_keys(self) -> tuple[str, ...]:
        """Registers read every second."""
        return (self.flow, self.target, self.opening, self.closing)

    @property
    def parameter_keys(self) -> dict[str, str]:
        """Control parameters by their short name."""
        return {
            "xp": self.xp,
            "tn": self.tn,
            "runtime": self.runtime,
            "nz": self.nz,
            "min_pulse": self.min_pulse,
        }


CIRCUITS: tuple[MixerCircuit, ...] = (
    MixerCircuit(
        key="circuit_1",
        flow="circuit_1_flow_temperature",
        target="circuit_1_flow_target",
        opening="circuit_1_valve_opening",
        closing="circuit_1_valve_closing",
        xp="param_11184",
        tn="param_11185",
        runtime="param_11186",
        nz="param_11187",
        min_pulse="param_11189",
        min_limit="param_11177",
        max_limit="param_11178",
        pump="circuit_1_pump",
        dhw_pump="dhw_pump",
        mode="circuit_1_mode",
    ),
    MixerCircuit(
        key="master",
        flow="master_flow_temperature",
        target="master_flow_target",
        opening="master_valve_opening",
        closing="master_valve_closing",
        xp="param_15184",
        tn="param_15185",
        runtime="param_15186",
        nz="param_15187",
        min_pulse="param_15189",
        min_limit="param_15177",
        max_limit="param_15178",
        dhw_pump="dhw_pump",
    ),
)

# Allowed ranges of the parameters a suggestion may change (manual appendix).
LIMITS = {"xp": (5, 250), "tn": (1, 999), "runtime": (5, 250), "nz": (1, 9)}


def circuits_for(keys: set[str]) -> tuple[MixerCircuit, ...]:
    """Circuits whose registers all exist in ``keys``."""
    return tuple(
        c
        for c in CIRCUITS
        if set(c.sample_keys) <= keys
        and set(c.parameter_keys.values()) <= keys
        and {c.min_limit, c.max_limit} <= keys
    )


def circuit_by_key(key: str) -> MixerCircuit:
    """Return the circuit with this key."""
    for circuit in CIRCUITS:
        if circuit.key == key:
            return circuit
    raise KeyError(key)


@dataclass(frozen=True)
class Sample:
    """One reading: time in seconds, temperatures in °C, relays as 0/1."""

    t: float
    flow: float | None
    target: float | None
    opening: bool | None
    closing: bool | None

    def as_dict(self) -> dict[str, Any]:
        """Compact form for the panel."""
        return {
            "t": round(self.t, 1),
            "flow": self.flow,
            "target": self.target,
            "open": None if self.opening is None else int(self.opening),
            "close": None if self.closing is None else int(self.closing),
        }


@dataclass(frozen=True)
class Advice:
    """A finding with a machine code, values for its text and suggestions."""

    code: str
    params: dict[str, Any]
    suggest: dict[str, float]

    def as_dict(self) -> dict[str, Any]:
        """Form for the panel."""
        return {"code": self.code, "params": self.params, "suggest": self.suggest}


def _clamp(name: str, value: float) -> int:
    low, high = LIMITS[name]
    return int(min(high, max(low, round(value))))


def runtime_seat_valve(stroke_mm: float, seconds_per_mm: float) -> float:
    """Valve run time of a seat valve (manual p. 94): stroke x actuator speed."""
    return stroke_mm * seconds_per_mm


def runtime_ball_valve(degrees: float, seconds_per_degree: float) -> float:
    """Valve run time of a ball valve (manual p. 94): angle x actuator speed."""
    return degrees * seconds_per_degree


def ziegler_nichols(critical_period: float, critical_xp: float) -> dict[str, int]:
    """Tn and Xp from the critical oscillation (manual p. 96)."""
    return {
        "tn": _clamp("tn", 0.85 * critical_period),
        "xp": _clamp("xp", 2.2 * critical_xp),
    }


def _relay_stats(
    samples: Sequence[Sample], attr: str, interval: float
) -> tuple[int, float]:
    """Number of switch-ons and seconds on for one relay."""
    pulses = 0
    on_time = 0.0
    previous = False
    for index, sample in enumerate(samples):
        state = getattr(sample, attr)
        if state is None:
            previous = False
            continue
        if state and not previous:
            pulses += 1
        if state:
            if index + 1 < len(samples):
                gap = samples[index + 1].t - sample.t
                on_time += gap if gap <= MAX_GAP_SECONDS else interval
            else:
                on_time += interval
        previous = bool(state)
    return pulses, on_time


def _reversals(samples: Sequence[Sample]) -> int:
    """How often the valve changed direction between two pulses."""
    last: str | None = None
    count = 0
    for sample in samples:
        direction = "open" if sample.opening else "close" if sample.closing else None
        if direction is None:
            continue
        if last is not None and direction != last:
            count += 1
        last = direction
    return count


def oscillation(
    times: Sequence[float], errors: Sequence[float], hysteresis: float
) -> dict[str, float] | None:
    """Period and amplitude of a steady oscillation of the deviation.

    A crossing is counted when the deviation passes from above +hysteresis to
    below -hysteresis or back. At least four crossings (two full periods) are
    needed; the period is twice the median time between crossings.
    """
    crossings: list[float] = []
    peaks: list[float] = []
    side = 0
    peak = 0.0
    for t, e in zip(times, errors, strict=True):
        if e > hysteresis and side <= 0:
            if side < 0:
                crossings.append(t)
                peaks.append(peak)
            side = 1
            peak = 0.0
        elif e < -hysteresis and side >= 0:
            if side > 0:
                crossings.append(t)
                peaks.append(peak)
            side = -1
            peak = 0.0
        peak = max(peak, abs(e))
    if len(crossings) < 4:
        return None
    halves = [b - a for a, b in itertools.pairwise(crossings)]
    period = 2 * median(halves)
    # Peak of each half wave that ended in a crossing (the first is partial).
    amplitude = median(peaks[1:])
    return {
        "period": round(period, 1),
        "amplitude": round(amplitude, 2),
        "cycles": len(crossings) // 2,
    }


def analyse(
    samples: Sequence[Sample],
    parameters: dict[str, float | None],
    interval: float = 1.0,
) -> dict[str, Any]:
    """Quality figures and advice for the samples of one circuit.

    ``parameters`` holds the current xp, tn, runtime, nz and min_pulse (None
    when not read).
    """
    valid = [s for s in samples if s.flow is not None and s.target is not None]
    duration = samples[-1].t - samples[0].t if len(samples) > 1 else 0.0
    result: dict[str, Any] = {
        "samples": len(samples),
        "duration": round(duration),
        "advice": [],
    }
    if len(valid) < 2:
        result["advice"] = [Advice("no_data", {}, {}).as_dict()]
        return result

    nz = parameters.get("nz") or 3
    half = nz / 2
    times = [s.t for s in valid]
    errors = [s.flow - s.target for s in valid]  # type: ignore[operator]
    abs_errors = [abs(e) for e in errors]
    in_zone = sum(1 for e in abs_errors if e <= half) / len(errors)
    mean_error = sum(errors) / len(errors)
    mae = sum(abs_errors) / len(errors)
    rms = math.sqrt(sum(e * e for e in errors) / len(errors))

    open_pulses, open_time = _relay_stats(samples, "opening", interval)
    close_pulses, close_time = _relay_stats(samples, "closing", interval)
    hours = duration / 3600 if duration > 0 else 0
    runtime = parameters.get("runtime")
    travel = (
        (open_time + close_time) / runtime * 100 if runtime else None
    )  # % of a full stroke
    osc = oscillation(times, errors, max(half / 2, 0.3))

    result.update(
        {
            "nz": nz,
            "in_zone": round(in_zone * 100),
            "mean_error": round(mean_error, 2),
            "mae": round(mae, 2),
            "rms": round(rms, 2),
            "max_error": round(max(abs_errors), 1),
            "open_pulses": open_pulses,
            "close_pulses": close_pulses,
            "open_time": round(open_time),
            "close_time": round(close_time),
            "pulses_per_hour": round((open_pulses + close_pulses) / hours)
            if hours
            else None,
            "reversals": _reversals(samples),
            "travel": round(travel) if travel is not None else None,
            "oscillation": osc,
        }
    )
    result["advice"] = [a.as_dict() for a in advise(result, parameters)]
    return result


def advise(
    figures: dict[str, Any], parameters: dict[str, float | None]
) -> list[Advice]:
    """Turn quality figures into findings, most important first."""
    duration = figures["duration"]
    if duration < MIN_ANALYSIS_SECONDS:
        return [
            Advice(
                "collect_more",
                {"minutes": math.ceil((MIN_ANALYSIS_SECONDS - duration) / 60)},
                {},
            )
        ]
    xp = parameters.get("xp")
    tn = parameters.get("tn")
    nz = figures["nz"]
    open_share = figures["open_time"] / duration
    close_share = figures["close_time"] / duration
    advice: list[Advice] = []

    # A valve driven to its end stop cannot control: tuning does not help.
    if open_share > 0.5 and figures["mean_error"] < -nz / 2:
        advice.append(Advice("saturated_open", {"share": round(open_share * 100)}, {}))
    elif close_share > 0.5 and figures["mean_error"] > nz / 2:
        advice.append(
            Advice("saturated_closed", {"share": round(close_share * 100)}, {})
        )

    osc = figures["oscillation"]
    if osc and osc["amplitude"] > nz / 2:
        params = {
            "period": osc["period"],
            "amplitude": osc["amplitude"],
            "cycles": osc["cycles"],
        }
        if tn is not None and tn >= 999 and xp is not None:
            # The user is searching the critical oscillation (manual p. 96).
            advice.append(
                Advice(
                    "critical", {**params, "xp": xp}, ziegler_nichols(osc["period"], xp)
                )
            )
        else:
            suggest: dict[str, float] = {}
            if xp is not None:
                suggest["xp"] = _clamp("xp", max(xp * 1.2, xp + 1))
            if tn is not None and tn < 0.85 * osc["period"]:
                suggest["tn"] = _clamp("tn", 0.85 * osc["period"])
            advice.append(Advice("oscillating", params, suggest))
    elif (
        not advice
        and figures["in_zone"] < 70
        and abs(figures["mean_error"]) > nz / 2
        and xp is not None
    ):
        advice.append(
            Advice(
                "sluggish",
                {"mean_error": figures["mean_error"]},
                {"xp": _clamp("xp", min(xp * 0.9, xp - 1))},
            )
        )

    per_hour = figures["pulses_per_hour"]
    if per_hour is not None and per_hour > 120 and figures["in_zone"] >= 80:
        suggest = {"nz": _clamp("nz", nz + 1)} if nz < LIMITS["nz"][1] else {}
        advice.append(Advice("valve_busy", {"per_hour": per_hour}, suggest))

    pulses = figures["open_pulses"] + figures["close_pulses"]
    if not advice and figures["in_zone"] >= 90 and pulses <= 2:
        # Nothing moved: the parameters cannot be judged without a step.
        advice.append(Advice("no_excitation", {"in_zone": figures["in_zone"]}, {}))
    if not advice and figures["in_zone"] >= 90:
        advice.append(Advice("stable", {"in_zone": figures["in_zone"]}, {}))
    if not advice:
        advice.append(Advice("acceptable", {"in_zone": figures["in_zone"]}, {}))
    return advice
