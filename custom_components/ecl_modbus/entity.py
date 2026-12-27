"""Base entity for ECL Modbus."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import EclConfigEntry, EclCoordinator
from .core.registers import Kind, Register

THERMOSTAT = "circuit_1_thermostat"
WATER_HEATER = "dhw_water_heater"
DEGREE_DAY_SENSORS = (
    "degree_days_yesterday",
    "heat_yesterday",
    "heat_per_degree_day",
)
BACKUP_BUTTON = "parameter_backup"

THERMOSTAT_INPUTS = {
    "circuit_1_mode",
    "circuit_1_comfort_setpoint",
    "circuit_1_setback_setpoint",
}
WATER_HEATER_INPUTS = {"dhw_mode", "dhw_setpoint"}


def unique_id_for(entry: EclConfigEntry, register: Any) -> str:
    """Return the unique ID of the entity for a register or derived value."""
    return key_unique_id(entry, register.key)


def key_unique_id(entry: EclConfigEntry, key: str) -> str:
    """Return the unique ID of the entity with ``key``."""
    return f"{entry.unique_id or entry.entry_id}_{key}"


def entity_keys(coordinator: EclCoordinator) -> dict[str, str]:
    """Key and platform of every entity the entry has with its selection."""
    keys = {r.key: r.kind.value for r in coordinator.registers}
    selected = set(keys)
    keys.update({d.key: d.kind.value for d in coordinator.derived})
    keys[BACKUP_BUTTON] = "button"
    if selected >= THERMOSTAT_INPUTS:
        keys[THERMOSTAT] = "climate"
    if selected >= WATER_HEATER_INPUTS:
        keys[WATER_HEATER] = "water_heater"
    if coordinator.tracks_degree_days:
        keys.update(dict.fromkeys(DEGREE_DAY_SENSORS, "sensor"))
    return keys


def registers_of(entry: EclConfigEntry, kind: Kind) -> list[Register]:
    """Return the selected registers of the entry that become ``kind``."""
    return [r for r in entry.runtime_data.coordinator.registers if r.kind is kind]


class EclDeviceEntity(CoordinatorEntity[EclCoordinator]):
    """An entity of the controller's device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EclCoordinator, key: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.key = key
        self._attr_unique_id = key_unique_id(entry, key)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            model_id=coordinator.application.name,
            configuration_url=f"http://{entry.data[CONF_HOST]}",
        )

    @property
    def data(self) -> dict[str, Any]:
        """The coordinator's latest values."""
        return self.coordinator.data or {}


class EclEntity(EclDeviceEntity):
    """An entity backed by one register."""

    def __init__(self, coordinator: EclCoordinator, register: Register) -> None:
        """Set up the entity."""
        super().__init__(coordinator, register.key)
        self.register = register
        if register.name:
            # Catalog parameter: named after the Danfoss manual.
            self._attr_name = register.name
            self._attr_entity_category = (
                EntityCategory.CONFIG
                if register.writable
                else EntityCategory.DIAGNOSTIC
            )
        else:
            self._attr_translation_key = register.key
        if register.icon:
            self._attr_icon = register.icon

    @property
    def value(self) -> Any:
        """The decoded value of the register, or None."""
        return (self.coordinator.data or {}).get(self.register.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Show where the value comes from."""
        attributes: dict[str, Any] = {
            "pnu": self.register.pnu,
            "modbus_address": self.register.address,
        }
        if self.register.doc_range is not None:
            attributes["setting_range"] = self.register.doc_range
            attributes["factory_setting"] = self.register.doc_default
            attributes["manual_page"] = self.register.doc_page
        if (deferred := self.coordinator.deferred_value(self.register.key)) is not None:
            # Written once the running calibration has ended.
            attributes["deferred_value"] = deferred
        if self.register.off_value is not None:
            attributes["off_value"] = self.register.off_value
            attributes["off"] = self.value == self.register.off_value
        return attributes

    @property
    def available(self) -> bool:
        """Unavailable while the controller does not answer this register."""
        return super().available and self.value is not None
