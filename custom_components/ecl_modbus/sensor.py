"""Sensors of an ECL controller."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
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
    """Add sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EclSensor(coordinator, register)
        for register in registers_of(entry, Kind.SENSOR)
    )


class EclSensor(EclEntity, SensorEntity):
    """A measured value."""

    def __init__(self, coordinator, register) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, register)
        self._attr_native_unit_of_measurement = register.unit
        if register.device_class:
            self._attr_device_class = SensorDeviceClass(register.device_class)
        if register.state_class:
            self._attr_state_class = SensorStateClass(register.state_class)
        if register.precision is not None:
            self._attr_suggested_display_precision = register.precision

    @property
    def native_value(self) -> float | int | None:
        """Return the value."""
        return self.value
