"""Websocket command the panel reads its structure from."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
import voluptuous as vol

from .const import CONF_REGISTERS, DOMAIN
from .core.registers import GROUP_ORDER, Kind
from .entity import unique_id_for


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_registers)
    websocket_api.async_register_command(hass, ws_set_registers)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/get"})
@callback
def ws_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return every loaded controller with its groups and entity IDs."""
    registry = er.async_get(hass)
    controllers = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        application = entry.runtime_data.application
        groups = []
        for group in GROUP_ORDER:
            items = []
            for register in entry.runtime_data.coordinator.registers:
                if register.group is not group:
                    continue
                entity_id = registry.async_get_entity_id(
                    register.kind.value, DOMAIN, unique_id_for(entry, register)
                )
                if entity_id is None:
                    continue
                items.append(
                    {
                        "key": register.key,
                        "kind": register.kind.value,
                        "entity_id": entity_id,
                        "pnu": register.pnu,
                        "writable": register.writable,
                        **(
                            {
                                "min": register.minimum,
                                "max": register.maximum,
                                "step": register.step,
                                "unit": register.unit,
                            }
                            if register.kind is Kind.NUMBER
                            else {}
                        ),
                        **(
                            {"options": list(register.options)}
                            if register.kind is Kind.SELECT
                            else {}
                        ),
                    }
                )
            if items:
                groups.append({"key": group.value, "items": items})
        controllers.append(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "application": application.name,
                "groups": groups,
            }
        )
    connection.send_result(msg["id"], {"controllers": controllers})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/registers",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_registers(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return every register the application knows and whether it is read."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    application = entry.runtime_data.application
    selected = {r.key for r in entry.runtime_data.coordinator.registers}
    translations = await async_get_translations(
        hass, hass.config.language, "entity", [DOMAIN]
    )
    registers = []
    for group in GROUP_ORDER:
        for register in application.registers:
            if register.group is not group:
                continue
            name = register.name or translations.get(
                f"component.{DOMAIN}.entity.{register.kind.value}.{register.key}.name",
                register.key,
            )
            registers.append(
                {
                    "key": register.key,
                    "name": name,
                    "group": group.value,
                    "kind": register.kind.value,
                    "pnu": register.pnu,
                    "unit": register.unit,
                    "writable": register.writable,
                    "default": register.polled_by_default,
                    "enabled": register.key in selected,
                    "range": register.doc_range,
                    "factory": register.doc_default,
                    "page": register.doc_page,
                }
            )
    connection.send_result(msg["id"], {"registers": registers})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_registers",
        vol.Required("entry_id"): str,
        vol.Required("registers"): [str],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_registers(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store which registers to read and reload the controller."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    application = entry.runtime_data.application
    keys = list(dict.fromkeys(msg["registers"]))
    known = {r.key for r in application.registers}
    unknown = [key for key in keys if key not in known]
    if unknown:
        connection.send_error(
            msg["id"], "invalid_format", f"Unknown registers: {', '.join(unknown)}"
        )
        return
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_REGISTERS: keys}
    )
    # Reload so the coordinator reads the new set and entities follow.
    await hass.config_entries.async_reload(entry.entry_id)
    connection.send_result(msg["id"], {"registers": keys})


def _loaded_entry(hass: HomeAssistant, entry_id: str) -> Any:
    """Return the loaded entry of this domain with ``entry_id``, or None."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.entry_id == entry_id:
            return entry
    return None
