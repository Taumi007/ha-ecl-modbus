"""Settings of an ECL controller."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EclConfigEntry
from .core.registers import Kind
from .entity import EclEntity, registers_of

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add numbers."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EclNumber(coordinator, register)
        for register in registers_of(entry, Kind.NUMBER)
    )


class EclNumber(EclEntity, NumberEntity):
    """A setting, written to the controller when changed."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, register) -> None:
        """Set up the number."""
        super().__init__(coordinator, register)
        self._attr_native_min_value = register.minimum
        self._attr_native_max_value = register.maximum
        self._attr_native_step = register.step
        self._attr_native_unit_of_measurement = register.unit
        if register.device_class:
            self._attr_device_class = NumberDeviceClass(register.device_class)

    @property
    def native_value(self) -> float | None:
        """Return the setting."""
        return self.value

    async def async_set_native_value(self, value: float) -> None:
        """Write the setting and check the controller took it over."""
        await self.coordinator.async_write(self.register, value)
