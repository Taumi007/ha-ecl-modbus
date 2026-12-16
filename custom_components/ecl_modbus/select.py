"""Operating modes of an ECL controller."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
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
    """Add selects."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EclSelect(coordinator, register)
        for register in registers_of(entry, Kind.SELECT)
    )


class EclSelect(EclEntity, SelectEntity):
    """An operating mode, written to the controller when changed."""

    def __init__(self, coordinator, register) -> None:
        """Set up the select."""
        super().__init__(coordinator, register)
        self._attr_options = list(register.options)

    @property
    def current_option(self) -> str | None:
        """Return the active mode."""
        return self.value

    async def async_select_option(self, option: str) -> None:
        """Write the mode and check the controller took it over."""
        await self.coordinator.async_write(self.register, option)
