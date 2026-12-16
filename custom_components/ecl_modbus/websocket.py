"""Websocket command the panel reads its structure from."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
import voluptuous as vol

from .const import DOMAIN
from .core.registers import GROUP_ORDER, Kind
from .entity import unique_id_for


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_get)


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
            for register in application.registers:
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
