"""Sensors of an ECL controller."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EclConfigEntry, EclCoordinator
from .core.derived import Derived
from .core.registers import Kind
from .entity import DEGREE_DAY_SENSORS, EclDeviceEntity, EclEntity, registers_of

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add sensors."""
    coordinator = entry.runtime_data.coordinator
    entities: list[SensorEntity] = [
        EclSensor(coordinator, register)
        for register in registers_of(entry, Kind.SENSOR)
    ]
    entities.extend(
        DerivedSensor(coordinator, derived)
        for derived in coordinator.derived
        if derived.kind is Kind.SENSOR
    )
    if coordinator.tracks_degree_days:
        entities.extend(DegreeDaySensor(coordinator, key) for key in DEGREE_DAY_SENSORS)
    async_add_entities(entities)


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


class DerivedSensor(EclDeviceEntity, SensorEntity):
    """A value computed from other registers."""

    def __init__(self, coordinator: EclCoordinator, derived: Derived) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, derived.key)
        self.derived = derived
        self._attr_translation_key = derived.key
        self._attr_native_unit_of_measurement = derived.unit
        if derived.device_class:
            self._attr_device_class = SensorDeviceClass(derived.device_class)
        if derived.state_class:
            self._attr_state_class = SensorStateClass(derived.state_class)
        if derived.precision is not None:
            self._attr_suggested_display_precision = derived.precision
        if derived.icon:
            self._attr_icon = derived.icon

    @property
    def native_value(self) -> float | None:
        """Return the computed value."""
        return self.data.get(self.derived.key)

    @property
    def available(self) -> bool:
        """Unavailable while an input is missing."""
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Name the registers it is computed from."""
        return {"computed_from": list(self.derived.inputs)}


DEGREE_DAY_UNITS = {
    "degree_days_yesterday": ("K·d", None, "mdi:calendar-today"),
    "heat_yesterday": (UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, None),
    "heat_per_degree_day": ("kWh/K·d", None, "mdi:chart-bell-curve"),
}
DEGREE_DAY_FIELDS = {
    "degree_days_yesterday": "degree_days",
    "heat_yesterday": "heat",
    "heat_per_degree_day": "heat_per_degree_day",
}


class DegreeDaySensor(EclDeviceEntity, SensorEntity):
    """Yesterday's heating degree days and the heat used per degree day."""

    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: EclCoordinator, key: str) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        unit, device_class, icon = DEGREE_DAY_UNITS[key]
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        if icon:
            self._attr_icon = icon

    @property
    def _result(self) -> dict[str, Any]:
        return self.coordinator.degree_days.result or {}

    @property
    def native_value(self) -> float | None:
        """Return yesterday's figure, or None if the day was not fully covered."""
        return self._result.get(DEGREE_DAY_FIELDS[self.key])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Say which day the figure is for."""
        result = self._result
        return {
            "day": result.get("day"),
            "complete": result.get("complete"),
            "mean_outdoor_temperature": result.get("mean_outdoor"),
            "mean_outdoor_temperature_today": (
                self.coordinator.degree_days.today_mean()
            ),
            "method": "HGT 20/12",
        }
