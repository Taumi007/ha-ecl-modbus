"""Heating degree days and heat used per degree day.

Austrian heating degree days (Heizgradtage, HGT 20/12): a day whose mean
outdoor temperature is below 12 °C counts 20 °C minus that mean; warmer days
count zero. Dividing the heat a day used by its degree days gives a figure
that is comparable between cold and mild days, so the effect of a changed
setting shows.

The mean is time weighted from the readings the coordinator gets. Gaps longer
than ``MAX_GAP_HOURS`` (a restart, the controller offline) are not counted.
A day with less than ``MIN_COVERAGE`` of its hours covered gives no result. After
a gap of more than ``MAX_HEAT_GAP_HOURS`` over midnight the heat of the new day is
unknown: the meter's step also holds what was used during the gap.

The state is a plain dict so it can be stored and survive a restart.
"""

from __future__ import annotations

from datetime import date
from typing import Any

BASE = 20.0  # °C: indoor reference
LIMIT = 12.0  # °C: heating limit
MAX_GAP_HOURS = 1.0
MIN_COVERAGE = 0.75
MAX_HEAT_GAP_HOURS = 24 * (1 - MIN_COVERAGE)


class DegreeDays:
    """Track today's mean outdoor temperature and heat; keep yesterday's result."""

    def __init__(self, state: dict[str, Any] | None = None) -> None:
        """Restore from a stored state."""
        state = state or {}
        self.day: str | None = state.get("day")
        self.weighted: float = state.get("weighted", 0.0)
        self.hours: float = state.get("hours", 0.0)
        self.energy_start: float | None = state.get("energy_start")
        self.heat_known: bool = state.get("heat_known", True)
        self.last_energy: float | None = state.get("last_energy")
        self.last_time: float | None = state.get("last_time")
        self.result: dict[str, Any] | None = state.get("result")

    def as_dict(self) -> dict[str, Any]:
        """Return the state to store."""
        return {
            "day": self.day,
            "weighted": self.weighted,
            "hours": self.hours,
            "energy_start": self.energy_start,
            "heat_known": self.heat_known,
            "last_energy": self.last_energy,
            "last_time": self.last_time,
            "result": self.result,
        }

    def update(
        self,
        today: date,
        timestamp: float,
        outdoor: float | None,
        energy: float | None,
    ) -> bool:
        """Add a reading; return True when a day was completed."""
        completed = False
        if self.day is not None and self.day != today.isoformat():
            self._close_day()
            completed = True
        if self.day != today.isoformat():
            self.day = today.isoformat()
            self.weighted = 0.0
            self.hours = 0.0
            self.heat_known = (
                self.last_time is None
                or timestamp - self.last_time <= MAX_HEAT_GAP_HOURS * 3600
            )
            # Today's heat counts from the last reading of the day before.
            self.energy_start = (
                self.last_energy if self.last_energy is not None else energy
            )

        if self.last_time is not None and outdoor is not None:
            hours = (timestamp - self.last_time) / 3600
            if 0 < hours <= MAX_GAP_HOURS:
                self.weighted += outdoor * hours
                self.hours += hours
        self.last_time = timestamp
        if energy is not None:
            if self.energy_start is None:
                self.energy_start = energy
            self.last_energy = energy
        return completed

    def _close_day(self) -> None:
        if self.hours < 24 * MIN_COVERAGE:
            self.result = {"day": self.day, "complete": False}
            return
        mean = self.weighted / self.hours
        degree_days = BASE - mean if mean < LIMIT else 0.0
        heat = (
            self.last_energy - self.energy_start
            if self.heat_known
            and self.last_energy is not None
            and self.energy_start is not None
            else None
        )
        self.result = {
            "day": self.day,
            "complete": True,
            "mean_outdoor": round(mean, 2),
            "degree_days": round(degree_days, 2),
            "heat": None if heat is None else round(heat, 1),
            "heat_per_degree_day": (
                round(heat / degree_days, 2)
                if heat is not None and degree_days > 0
                else None
            ),
        }

    def today_mean(self) -> float | None:
        """Mean outdoor temperature so far today."""
        return round(self.weighted / self.hours, 2) if self.hours else None
