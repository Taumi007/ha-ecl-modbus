"""Which writes may reach the controller while a calibration runs.

A calibration judges the flow after a step of its target. A setpoint, heat
curve or mode changed meanwhile (by an automation or another integration)
moves the target as well and falsifies the result; a changed control parameter
makes it wrong. So the first are kept until the calibration has ended and the
others refused. Switching to frost protection or manual mode always goes
through: the calibration notices the mode and stops.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .registers import Group, Register

MODE = "circuit_1_mode"
IMMEDIATE_MODES = ("manual", "frost_protection")
DEFERRED = frozenset(
    {
        MODE,
        "circuit_1_comfort_setpoint",
        "circuit_1_setback_setpoint",
        "circuit_1_heat_curve",
    }
)
# The master's target follows circuit 1, so both groups matter to both circuits.
HELD_GROUPS = (Group.CIRCUIT_1, Group.MASTER)
MAX_AGE = 3600.0
"""Kept changes older than this are not written after a restart."""


class Verdict(Enum):
    """What happens to a write."""

    PASS = "pass"
    DEFER = "defer"
    REFUSE = "refuse"


@dataclass(frozen=True)
class Deferred:
    """A change to write once the calibration has ended."""

    value: float | str
    time: float


def mode_is_immediate(values: Mapping[str, Any]) -> bool:
    """Whether the circuit is in a mode no kept change may leave."""
    return values.get(MODE) in IMMEDIATE_MODES


@dataclass
class WriteHold:
    """The changes kept during one calibration; the last value counts."""

    deferred: dict[str, Deferred] = field(default_factory=dict)

    def verdict(
        self, register: Register, value: Any, values: Mapping[str, Any]
    ) -> Verdict:
        """Decide about a write; ``values`` are the controller's settings."""
        if register.group not in HELD_GROUPS:
            return Verdict.PASS
        if register.key not in DEFERRED:
            return Verdict.REFUSE
        if register.key == MODE and (
            value in IMMEDIATE_MODES or mode_is_immediate(values)
        ):
            return Verdict.PASS
        return Verdict.DEFER

    def keep(self, key: str, value: float | str, now: float) -> bool:
        """Keep a change; False if the same value is kept already."""
        old = self.deferred.get(key)
        if old is not None and old.value == value:
            return False
        self.deferred[key] = Deferred(value, now)
        return True

    def as_dict(self) -> dict[str, dict[str, Any]]:
        """For ``.storage``."""
        return {k: {"value": d.value, "time": d.time} for k, d in self.deferred.items()}
