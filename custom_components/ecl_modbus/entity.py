"""Base entity for ECL Modbus."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import EclConfigEntry, EclCoordinator
from .core.registers import Kind, Register


def unique_id_for(entry: EclConfigEntry, register: Register) -> str:
    """Return the unique ID of the entity for ``register``."""
    return f"{entry.unique_id or entry.entry_id}_{register.key}"


def registers_of(entry: EclConfigEntry, kind: Kind) -> list[Register]:
    """Return the selected registers of the entry that become ``kind``."""
    return [r for r in entry.runtime_data.coordinator.registers if r.kind is kind]


class EclEntity(CoordinatorEntity[EclCoordinator]):
    """An entity backed by one register."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EclCoordinator, register: Register) -> None:
        """Set up the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.register = register
        if register.name:
            # Catalog parameter: named after the Danfoss manual, shown as diagnostic.
            self._attr_name = register.name
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        else:
            self._attr_translation_key = register.key
        self._attr_unique_id = unique_id_for(entry, register)
        if register.icon:
            self._attr_icon = register.icon
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            model_id=coordinator.application.name,
            configuration_url=f"http://{entry.data[CONF_HOST]}",
        )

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
        return attributes

    @property
    def available(self) -> bool:
        """Unavailable while the controller does not answer this register."""
        return super().available and self.value is not None
