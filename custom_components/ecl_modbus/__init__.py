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
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.typing import ConfigType
from modbus_connection import ModbusTcpParams

from .calibration import (
    CalibrationStore,
    async_notify_not_restored,
    async_restore_interrupted,
    async_stop_calibrations,
)
from .const import CONF_APPLICATION, CONF_UNIT_ID, DOMAIN, READ_TIMEOUT
from .coordinator import (
    EclConfigEntry,
    EclCoordinator,
    EclRuntimeData,
    degree_days_store,
)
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
    _async_follow_address(hass, entry)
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
    # Nobody may be there to restore the controller after the unload (the entry
    # can be disabled or removed), so a running calibration does it now.
    await async_stop_calibrations(entry)
    await entry.runtime_data.coordinator.async_save_degree_days()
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


async def async_remove_entry(hass: HomeAssistant, entry: EclConfigEntry) -> None:
    """Delete what the entry stored; say so if the controller is not restored."""
    calibration_store = CalibrationStore(hass, entry.entry_id)
    await calibration_store.async_load()
    if calibration_store.active:
        await async_notify_not_restored(hass, entry, calibration_store.active)
    await calibration_store.async_remove()
    await ParameterStore(hass, entry.entry_id).async_remove()
    await degree_days_store(hass, entry).async_remove()


@callback
def _async_follow_address(hass: HomeAssistant, entry: EclConfigEntry) -> None:
    """Keep device and entities when the controller's address was changed.

    Their IDs start with the entry's unique ID, which holds the address.
    """
    new = entry.unique_id or entry.entry_id
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        old = next((i[1] for i in device.identifiers if i[0] == DOMAIN), new)
        if old == new or devices.async_get_device(identifiers={(DOMAIN, new)}):
            continue
        for entity in er.async_entries_for_device(
            entities, device.id, include_disabled_entities=True
        ):
            if entity.platform != DOMAIN or not entity.unique_id.startswith(f"{old}_"):
                continue
            entities.async_update_entity(
                entity.entity_id,
                new_unique_id=f"{new}{entity.unique_id.removeprefix(old)}",
            )
        devices.async_update_device(device.id, new_identifiers={(DOMAIN, new)})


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
