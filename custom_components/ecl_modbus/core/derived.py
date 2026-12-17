"""Values computed from registers the controller already delivers.

Nothing here reads the controller: every derived value is a function of
decoded register values. A derived value exists only while all of its input
registers are selected for reading.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .registers import Group, Kind

# Heat capacity of water per litre: 4.186 kJ/(kg K) / 3600 ≈ 1.163 Wh/(L K).
WATER_WH_PER_L_K = 1.163

Values = Mapping[str, Any]


@dataclass(frozen=True, kw_only=True)
class Derived:
    """A sensor or binary sensor computed from other registers."""

    key: str
    inputs: tuple[str, ...]
    kind: Kind
    group: Group
    compute: Callable[..., Any]
    unit: str | None = None
    device_class: str | None = None
    state_class: str | None = None
    precision: int | None = None
    icon: str | None = None

    def value(self, values: Values) -> Any:
        """Return the derived value, or None while an input is missing."""
        args = [values.get(key) for key in self.inputs]
        if any(arg is None for arg in args):
            return None
        return self.compute(*args)


def _difference(a: float, b: float) -> float:
    return round(a - b, 2)


def _power(flow_l_h: float, flow_temp: float, return_temp: float) -> float:
    """Thermal power in kW from flow rate and spread."""
    return round(flow_l_h * (flow_temp - return_temp) * WATER_WH_PER_L_K / 1000, 2)


def _at_or_above(value: float, limit: float) -> bool:
    return value >= limit


def _temperature_difference(key: str, a: str, b: str, group: Group, icon: str):
    return Derived(
        key=key,
        inputs=(a, b),
        kind=Kind.SENSOR,
        group=group,
        compute=_difference,
        unit="K",
        state_class="measurement",
        precision=1,
        icon=icon,
    )


DERIVED: tuple[Derived, ...] = (
    _temperature_difference(
        "supply_spread",
        "supply_flow_temperature",
        "supply_return_temperature",
        Group.SUPPLY,
        "mdi:thermometer-lines",
    ),
    Derived(
        key="supply_power_calculated",
        inputs=(
            "supply_flow_rate",
            "supply_flow_temperature",
            "supply_return_temperature",
        ),
        kind=Kind.SENSOR,
        group=Group.SUPPLY,
        compute=_power,
        unit="kW",
        device_class="power",
        state_class="measurement",
        precision=1,
    ),
    _temperature_difference(
        "master_deviation",
        "master_flow_temperature",
        "master_flow_target",
        Group.MASTER,
        "mdi:target",
    ),
    _temperature_difference(
        "circuit_1_spread",
        "circuit_1_flow_temperature",
        "circuit_1_return_temperature",
        Group.CIRCUIT_1,
        "mdi:thermometer-lines",
    ),
    _temperature_difference(
        "circuit_1_deviation",
        "circuit_1_flow_temperature",
        "circuit_1_flow_target",
        Group.CIRCUIT_1,
        "mdi:target",
    ),
    Derived(
        key="circuit_1_return_limit_active",
        inputs=("circuit_1_return_temperature", "circuit_1_return_limit"),
        kind=Kind.BINARY_SENSOR,
        group=Group.CIRCUIT_1,
        compute=_at_or_above,
        icon="mdi:thermometer-chevron-down",
    ),
    Derived(
        key="supply_return_limit_active",
        inputs=("supply_return_temperature", "supply_return_limit"),
        kind=Kind.BINARY_SENSOR,
        group=Group.SUPPLY,
        compute=_at_or_above,
        icon="mdi:thermometer-chevron-down",
    ),
)


def available(selected: Iterable[str]) -> tuple[Derived, ...]:
    """Return the derived values whose inputs are all read."""
    keys = set(selected)
    return tuple(d for d in DERIVED if keys.issuperset(d.inputs))


def compute_all(derived: Iterable[Derived], values: Values) -> dict[str, Any]:
    """Return every derived value by key."""
    return {d.key: d.value(values) for d in derived}


# --- Heating circuit explanation ------------------------------------------

DEVIATION_LIMIT = 5.0  # K: flow further than this from its target is reported

REASON_TEXT = {
    "frost_protection": "Frost protection: the circuit only heats to keep it from "
    "freezing.",
    "manual": "Manual mode: the controller's outputs are set by hand.",
    "pump_off": "Pump off: no heat demand (summer cut-out, setback period or "
    "optimised stop).",
    "dhw_priority": "Hot water priority: the circuit is held back while the tank "
    "charges.",
    "return_limit": "Return limit: return {return_temp} °C has reached its limit "
    "{limit} °C, the flow target is lowered.",
    "flow_above": "Flow {flow} °C is {deviation} K above its target {target} °C.",
    "flow_below": "Flow {flow} °C is {deviation} K below its target {target} °C.",
    "heat_curve": "Following the heat curve: flow target {target} °C at {outdoor} °C "
    "outside.",
    "heat_curve_no_outdoor": "Following the heat curve: flow target {target} °C.",
}


@dataclass(frozen=True)
class Reason:
    """Why heating circuit 1 does what it does: a code and its numbers."""

    code: str
    params: dict[str, str]

    @property
    def text(self) -> str:
        """The reason as an English sentence."""
        return REASON_TEXT[self.code].format(**self.params)


def _fmt(value: float) -> str:
    return f"{value:.1f}"


def circuit_reason(values: Values) -> Reason | None:
    """Explain what heating circuit 1 is doing and why."""
    mode = values.get("circuit_1_mode")
    pump = values.get("circuit_1_pump")
    flow = values.get("circuit_1_flow_temperature")
    target = values.get("circuit_1_flow_target")
    return_temp = values.get("circuit_1_return_temperature")
    return_limit = values.get("circuit_1_return_limit")
    outdoor = values.get("outdoor_temperature")
    if mode is None:
        return None
    if mode in ("frost_protection", "manual"):
        return Reason(mode, {})
    if pump is False:
        return Reason("pump_off", {})
    if values.get("circuit_1_dhw_priority"):
        return Reason("dhw_priority", {})
    if (
        return_temp is not None
        and return_limit is not None
        and return_temp >= return_limit
    ):
        return Reason(
            "return_limit",
            {"return_temp": _fmt(return_temp), "limit": _fmt(return_limit)},
        )
    if flow is None or target is None:
        return None
    deviation = flow - target
    if abs(deviation) > DEVIATION_LIMIT:
        return Reason(
            "flow_above" if deviation > 0 else "flow_below",
            {
                "flow": _fmt(flow),
                "deviation": _fmt(abs(deviation)),
                "target": _fmt(target),
            },
        )
    if outdoor is None:
        return Reason("heat_curve_no_outdoor", {"target": _fmt(target)})
    return Reason("heat_curve", {"target": _fmt(target), "outdoor": _fmt(outdoor)})
