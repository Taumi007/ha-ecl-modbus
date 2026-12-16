"""Relay outputs of an ECL controller."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EclConfigEntry
from .core.registers import Kind
from .entity import EclEntity, registers_of

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add binary sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EclBinarySensor(coordinator, register)
        for register in registers_of(entry, Kind.BINARY_SENSOR)
    )


class EclBinarySensor(EclEntity, BinarySensorEntity):
    """A relay output or status bit."""

    @property
    def is_on(self) -> bool | None:
        """Return whether the output is active."""
        return self.value
