"""Button that saves a snapshot of the controller's parameters."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import EclConfigEntry, EclCoordinator
from .entity import BACKUP_BUTTON, EclDeviceEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EclConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button."""
    async_add_entities([ParameterBackupButton(entry.runtime_data.coordinator)])


class ParameterBackupButton(EclDeviceEntity, ButtonEntity):
    """Read every parameter once and keep it as a snapshot (reads only)."""

    _attr_translation_key = BACKUP_BUTTON
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:content-save-cog"

    def __init__(self, coordinator: EclCoordinator) -> None:
        """Set up the button."""
        super().__init__(coordinator, BACKUP_BUTTON)

    async def async_press(self) -> None:
        """Save a snapshot."""
        entry = self.coordinator.config_entry
        await entry.runtime_data.parameters.async_create(self.coordinator)
