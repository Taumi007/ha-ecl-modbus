"""Parameter snapshots of a controller, kept in .storage.

A snapshot reads every parameter of the application once, selected for
polling or not, and stores the decoded value and raw word of each. Nothing is
written to the controller.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.ulid import ulid_now

from .const import DOMAIN, LOGGER
from .core.backup import KEEP, compare, snapshot
from .core.registers import Register

if TYPE_CHECKING:
    from .coordinator import EclCoordinator


def parameter_registers(coordinator: EclCoordinator) -> tuple[Register, ...]:
    """Registers a snapshot reads: the catalog and every writable setting."""
    return tuple(
        r
        for r in coordinator.application.registers
        if r.doc_range is not None or r.writable
    )


class ParameterStore:
    """Snapshots of one controller, newest first."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Set up the store."""
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry_id}.parameters"
        )
        self.snapshots: list[dict[str, Any]] = []

    async def async_load(self) -> None:
        """Load stored snapshots."""
        data = await self._store.async_load() or {}
        self.snapshots = data.get("snapshots", [])

    async def async_remove(self) -> None:
        """Delete the stored snapshots."""
        await self._store.async_remove()

    async def async_create(self, coordinator: EclCoordinator) -> dict[str, Any]:
        """Read all parameters and keep them as the newest snapshot."""
        registers = parameter_registers(coordinator)
        values = await coordinator.async_read_parameters(registers)
        entry = {
            "id": ulid_now(),
            "created": dt_util.utcnow().isoformat(),
            "values": snapshot(registers, values),
        }
        self.snapshots = [entry, *self.snapshots][:KEEP]
        await self._store.async_save({"snapshots": self.snapshots})
        read = sum(1 for v in entry["values"].values() if v["value"] is not None)
        LOGGER.info(
            "Saved %s of %s parameters of %s",
            read,
            len(registers),
            coordinator.config_entry.title,
        )
        return entry

    async def async_delete(self, snapshot_id: str) -> bool:
        """Remove a snapshot; return whether it existed."""
        before = len(self.snapshots)
        self.snapshots = [s for s in self.snapshots if s["id"] != snapshot_id]
        if len(self.snapshots) == before:
            return False
        await self._store.async_save({"snapshots": self.snapshots})
        return True

    def summary(self) -> list[dict[str, Any]]:
        """Snapshots without their values."""
        return [
            {
                "id": s["id"],
                "created": s["created"],
                "read": sum(1 for v in s["values"].values() if v["value"] is not None),
                "total": len(s["values"]),
            }
            for s in self.snapshots
        ]

    def rows(
        self, coordinator: EclCoordinator, snapshot_id: str
    ) -> list[dict[str, Any]] | None:
        """Rows of a snapshot compared with the one before it."""
        for index, current in enumerate(self.snapshots):
            if current["id"] != snapshot_id:
                continue
            previous = (
                self.snapshots[index + 1]["values"]
                if index + 1 < len(self.snapshots)
                else None
            )
            return compare(
                parameter_registers(coordinator), current["values"], previous
            )
        return None
