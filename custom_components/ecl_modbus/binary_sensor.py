"""Relay outputs of an ECL controller."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EclConfigEntry, EclCoordinator
from .core.derived import Derived
from .core.registers import Kind
from .entity import EclDeviceEntity, EclEntity, registers_of

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add binary sensors."""
    coordinator = entry.runtime_data.coordinator
    entities: list[BinarySensorEntity] = [
        EclBinarySensor(coordinator, register)
        for register in registers_of(entry, Kind.BINARY_SENSOR)
    ]
    entities.extend(
        DerivedBinarySensor(coordinator, derived)
        for derived in coordinator.derived
        if derived.kind is Kind.BINARY_SENSOR
    )
    async_add_entities(entities)


class EclBinarySensor(EclEntity, BinarySensorEntity):
    """A relay output or status bit."""

    @property
    def is_on(self) -> bool | None:
        """Return whether the output is active."""
        return self.value


class DerivedBinarySensor(EclDeviceEntity, BinarySensorEntity):
    """A state computed from other registers, such as an active limit."""

    def __init__(self, coordinator: EclCoordinator, derived: Derived) -> None:
        """Set up the binary sensor."""
        super().__init__(coordinator, derived.key)
        self.derived = derived
        self._attr_translation_key = derived.key
        if derived.icon:
            self._attr_icon = derived.icon

    @property
    def is_on(self) -> bool | None:
        """Return the computed state."""
        return self.data.get(self.derived.key)

    @property
    def available(self) -> bool:
        """Unavailable while an input is missing."""
        return super().available and self.is_on is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Name the registers it is computed from."""
        return {"computed_from": list(self.derived.inputs)}
