"""Danfoss ECL Comfort controllers over the shared Modbus connection.

The controller is a Modbus device. This integration does not own a connection:
it borrows a unit from the ``modbus`` integration (``async_get_unit``), which
shares one connection per device between every integration that uses it.
"""

from __future__ import annotations

from homeassistant.components.modbus import async_get_unit
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType
from modbus_connection import ModbusTcpParams

from .calibration import CalibrationStore, async_restore_interrupted
from .const import CONF_APPLICATION, CONF_UNIT_ID, DOMAIN, READ_TIMEOUT
from .coordinator import EclConfigEntry, EclCoordinator, EclRuntimeData
from .core.applications import APPLICATIONS
from .entity import entity_keys, key_unique_id
from .panel import async_register_panel, async_unregister_panel
from .parameters import ParameterStore
from .websocket import async_setup_websocket

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.WATER_HEATER,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the websocket commands once."""
    async_setup_websocket(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EclConfigEntry) -> bool:
    """Set up a controller from a config entry."""
    application = APPLICATIONS.get(entry.data[CONF_APPLICATION])
    if application is None:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="unknown_application",
            translation_placeholders={"application": entry.data[CONF_APPLICATION]},
        )

    try:
        unit = async_get_unit(
            hass,
            entry,
            ModbusTcpParams(host=entry.data[CONF_HOST], port=entry.data[CONF_PORT]),
            entry.data[CONF_UNIT_ID],
        )
    except HomeAssistantError as err:
        # Another integration holds this device with other link settings.
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="link_settings_in_use",
            translation_placeholders={"error": str(err)},
        ) from err
    unit.require_timeout(READ_TIMEOUT)

    coordinator = EclCoordinator(hass, entry, unit, application)
    await coordinator.async_config_entry_first_refresh()
    parameters = ParameterStore(hass, entry.entry_id)
    await parameters.async_load()
    calibration_store = CalibrationStore(hass, entry.entry_id)
    await calibration_store.async_load()
    entry.runtime_data = EclRuntimeData(
        coordinator, application, parameters, calibration_store
    )
    _async_remove_unselected(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_register_panel(hass)
    if calibration_store.active:
        # A calibration the user started did not finish: put back the values
        # it changed (the only write that does not follow a user action).
        entry.async_create_background_task(
            hass,
            async_restore_interrupted(hass, entry),
            "ecl_modbus restore interrupted calibration",
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EclConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        for sampler in entry.runtime_data.samplers.values():
            sampler.close()
        others = [
            e
            for e in hass.config_entries.async_loaded_entries(DOMAIN)
            if e.entry_id != entry.entry_id
        ]
        if not others:
            async_unregister_panel(hass)
    return unloaded


@callback
def _async_remove_unselected(hass: HomeAssistant, entry: EclConfigEntry) -> None:
    """Drop the entities of registers the user no longer reads."""
    registry = er.async_get(hass)
    # A parameter can change platform (sensor in 0.2, number or select now).
    expected = {
        (platform, key_unique_id(entry, key))
        for key, platform in entity_keys(entry.runtime_data.coordinator).items()
    }
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (entity.domain, entity.unique_id) not in expected:
            registry.async_remove(entity.entity_id)
