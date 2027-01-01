"""Heating circuit 1 as a thermostat.

The ECL controller has no room temperature of its own: the thermostat shows
the room sensor chosen in the options, or none. Its presets are the
controller's operating modes; the target temperature is the comfort setpoint,
or the setback setpoint while the circuit runs constant setback. Every write
goes through the coordinator (range check, read back).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_ROOM_SENSOR, DOMAIN
from .coordinator import EclConfigEntry, EclCoordinator
from .core.derived import circuit_reason
from .entity import THERMOSTAT, THERMOSTAT_INPUTS, EclDeviceEntity

PARALLEL_UPDATES = 1

NATIVE_TEMPERATURES = hasattr(ClimateEntity, "native_current_temperature")

MODE = "circuit_1_mode"
COMFORT = "circuit_1_comfort_setpoint"
SETBACK = "circuit_1_setback_setpoint"
OFF_MODE = "frost_protection"
ON_MODE = "scheduled"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the thermostat if its registers are read."""
    coordinator = entry.runtime_data.coordinator
    if {r.key for r in coordinator.registers} >= THERMOSTAT_INPUTS:
        async_add_entities([CircuitThermostat(coordinator)])


class CircuitThermostat(EclDeviceEntity, ClimateEntity):
    """Operating mode and room setpoints of heating circuit 1."""

    _attr_translation_key = "circuit_1"
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: EclCoordinator) -> None:
        """Set up the thermostat."""
        super().__init__(coordinator, THERMOSTAT)
        application = coordinator.application
        self._mode = application.by_key(MODE)
        self._comfort = application.by_key(COMFORT)
        self._setback = application.by_key(SETBACK)
        self._attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
        self._attr_preset_modes = list(self._mode.options)
        self._attr_min_temp = self._comfort.minimum
        self._attr_max_temp = self._comfort.maximum
        self._attr_target_temperature_step = self._comfort.step
        self._room_sensor: str | None = coordinator.config_entry.options.get(
            CONF_ROOM_SENSOR
        )

    async def async_added_to_hass(self) -> None:
        """Follow the room sensor."""
        await super().async_added_to_hass()
        if self._room_sensor:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._room_sensor], self._room_changed
                )
            )

    @callback
    def _room_changed(self, event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    # --- State --------------------------------------------------------------

    @property
    def available(self) -> bool:
        """Available while the mode is known."""
        return super().available and self.data.get(MODE) is not None

    @property
    def preset_mode(self) -> str | None:
        """The controller's operating mode."""
        return self.data.get(MODE)

    @property
    def hvac_mode(self) -> HVACMode:
        """Off is frost protection; every other mode heats."""
        return HVACMode.OFF if self.preset_mode == OFF_MODE else HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        """Heating while the circuit pump runs."""
        pump = self.data.get("circuit_1_pump")
        if pump is None:
            return None
        if pump:
            return HVACAction.HEATING
        return HVACAction.OFF if self.hvac_mode == HVACMode.OFF else HVACAction.IDLE

    @property
    def _target_register(self):
        return self._setback if self.preset_mode == "setback" else self._comfort

    def _target_temperature(self) -> float | None:
        """Comfort setpoint, or the setback setpoint in constant setback."""
        return self.data.get(self._target_register.key)

    def _current_temperature(self) -> float | None:
        """Temperature of the chosen room sensor."""
        if not self._room_sensor:
            return None
        state = self.hass.states.get(self._room_sensor)
        try:
            return float(state.state) if state else None
        except ValueError:
            return None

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
        """Both setpoints, the flow temperatures and why the circuit acts so."""
        data = self.data
        reason = circuit_reason(data)
        waiting = {
            "deferred_preset_mode": self.coordinator.deferred_value(MODE),
            "deferred_temperature": self.coordinator.deferred_value(
                self._target_register.key
            ),
        }
        return {
            # Written once the running calibration has ended.
            **{key: value for key, value in waiting.items() if value is not None},
            "comfort_setpoint": data.get(COMFORT),
            "setback_setpoint": data.get(SETBACK),
            "flow_temperature": data.get("circuit_1_flow_temperature"),
            "flow_target": data.get("circuit_1_flow_target"),
            "return_temperature": data.get("circuit_1_return_temperature"),
            "heat_curve": data.get("circuit_1_heat_curve"),
            "outdoor_temperature": data.get("outdoor_temperature"),
            "room_sensor": self._room_sensor,
            "reason": reason.text if reason else None,
            "reason_code": reason.code if reason else None,
            "reason_params": reason.params if reason else None,
        }

    # --- Commands -----------------------------------------------------------

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Write the mode if one is given, then the setpoint that mode uses."""
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            if hvac_mode not in self.hvac_modes:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_value",
                    translation_placeholders={"error": str(hvac_mode)},
                )
            await self.async_set_hvac_mode(hvac_mode)
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        await self.coordinator.async_write(self._target_register, temperature)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Write the operating mode."""
        if preset_mode not in self._mode.options:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_value",
                translation_placeholders={"error": preset_mode},
            )
        await self.coordinator.async_write(self._mode, preset_mode)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Off means frost protection; heat returns to the weekly schedule."""
        if hvac_mode == HVACMode.OFF:
            await self.async_set_preset_mode(OFF_MODE)
        elif self.hvac_mode == HVACMode.OFF:
            await self.async_set_preset_mode(ON_MODE)

    async def async_turn_on(self) -> None:
        """Return to the weekly schedule."""
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        """Switch to frost protection."""
        await self.async_set_hvac_mode(HVACMode.OFF)
