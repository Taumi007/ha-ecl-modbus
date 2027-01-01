"""Hot water as a water heater.

The operation modes are the controller's operating modes for the hot water
circuit; off is frost protection. The target is the hot water setpoint.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.water_heater import (
    ATTR_OPERATION_MODE,
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import EclConfigEntry, EclCoordinator
from .entity import WATER_HEATER, WATER_HEATER_INPUTS, EclDeviceEntity

PARALLEL_UPDATES = 1

NATIVE_TEMPERATURES = hasattr(WaterHeaterEntity, "native_current_temperature")

MODE = "dhw_mode"
SETPOINT = "dhw_setpoint"
OFF_MODE = "frost_protection"
ON_MODE = "scheduled"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the water heater if its registers are read."""
    coordinator = entry.runtime_data.coordinator
    if {r.key for r in coordinator.registers} >= WATER_HEATER_INPUTS:
        async_add_entities([HotWater(coordinator)])


class HotWater(EclDeviceEntity, WaterHeaterEntity):
    """Hot water tank of the controller."""

    _attr_translation_key = "dhw"
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.OPERATION_MODE
        | WaterHeaterEntityFeature.ON_OFF
    )

    def __init__(self, coordinator: EclCoordinator) -> None:
        """Set up the water heater."""
        super().__init__(coordinator, WATER_HEATER)
        application = coordinator.application
        self._mode = application.by_key(MODE)
        self._setpoint = application.by_key(SETPOINT)
        self._attr_operation_list = list(self._mode.options)
        self._attr_min_temp = self._setpoint.minimum
        self._attr_max_temp = self._setpoint.maximum
        self._attr_target_temperature_step = self._setpoint.step

    @property
    def available(self) -> bool:
        """Available while the mode is known."""
        return super().available and self.data.get(MODE) is not None

    @property
    def current_operation(self) -> str | None:
        """The controller's operating mode for hot water."""
        return self.data.get(MODE)

    def _current_temperature(self) -> float | None:
        """Tank temperature."""
        return self.data.get("dhw_temperature")

    def _target_temperature(self) -> float | None:
        """Hot water setpoint."""
        return self.data.get(SETPOINT)

    # Home Assistant 2026.12 renamed temperatures to native_*; expose them under
    # the names the running release expects (as ha-climate-mesh does).
    if NATIVE_TEMPERATURES:
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
        native_current_temperature = property(_current_temperature)
        native_target_temperature = property(_target_temperature)
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
        current_temperature = property(_current_temperature)
        target_temperature = property(_target_temperature)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Whether the charging pump runs."""
        return {"charging_pump": self.data.get("dhw_pump")}

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Write the mode if one is given, then the hot water setpoint."""
        if (mode := kwargs.get(ATTR_OPERATION_MODE)) is not None:
            await self.async_set_operation_mode(mode)
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        await self.coordinator.async_write(self._setpoint, temperature)

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        """Write the operating mode."""
        if operation_mode not in self._mode.options:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_value",
                translation_placeholders={"error": operation_mode},
            )
        await self.coordinator.async_write(self._mode, operation_mode)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Return to the weekly schedule."""
        if self.current_operation == OFF_MODE:
            await self.async_set_operation_mode(ON_MODE)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch to frost protection."""
        await self.async_set_operation_mode(OFF_MODE)
