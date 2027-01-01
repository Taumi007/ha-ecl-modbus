"""Config flow for ECL Modbus."""

from __future__ import annotations

from typing import Any

from homeassistant.components.modbus import async_get_temporary_unit
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)
from modbus_connection import (
    ModbusConnectionError,
    ModbusExceptionError,
    ModbusProtocolError,
    ModbusTcpParams,
    ModbusTimeoutError,
)
import voluptuous as vol

from .const import (
    CONF_APPLICATION,
    CONF_ROOM_SENSOR,
    CONF_SCAN_INTERVAL,
    CONF_SLOW_INTERVAL,
    CONF_UNIT_ID,
    DEFAULT_APPLICATION,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLOW_INTERVAL,
    DEFAULT_UNIT_ID,
    DOMAIN,
    LOGGER,
    READ_TIMEOUT,
)
from .core.applications import APPLICATIONS


def _port_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
    )


def _user_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)
            ): TextSelector(),
            vol.Required(
                CONF_HOST, default=defaults.get(CONF_HOST, "")
            ): TextSelector(),
            vol.Required(
                CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)
            ): _port_selector(),
            vol.Required(
                CONF_UNIT_ID, default=defaults.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)
            ): NumberSelector(
                NumberSelectorConfig(min=1, max=255, mode=NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_APPLICATION,
                default=defaults.get(CONF_APPLICATION, DEFAULT_APPLICATION),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=app.key, label=app.name)
                        for app in APPLICATIONS.values()
                    ]
                )
            ),
        }
    )


async def _async_probe(hass: HomeAssistant, data: dict[str, Any]) -> str | None:
    """Read one register the application must answer; return an error key."""
    application = APPLICATIONS[data[CONF_APPLICATION]]
    try:
        async with async_get_temporary_unit(
            hass,
            ModbusTcpParams(host=data[CONF_HOST], port=data[CONF_PORT]),
            data[CONF_UNIT_ID],
        ) as unit:
            unit.require_timeout(READ_TIMEOUT)
            await unit.read_holding_registers(application.probe_address, 1)
    except ModbusExceptionError:
        return "not_ecl"
    except (
        ModbusConnectionError,
        ModbusTimeoutError,
        ModbusProtocolError,
        OSError,
    ):
        return "cannot_connect"
    except HomeAssistantError:
        return "link_settings_in_use"
    except Exception:
        LOGGER.exception("Unexpected error while probing the controller")
        return "unknown"
    return None


def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
    data = dict(user_input)
    data[CONF_HOST] = data[CONF_HOST].strip()
    data[CONF_PORT] = int(data[CONF_PORT])
    data[CONF_UNIT_ID] = int(data[CONF_UNIT_ID])
    return data


class EclModbusConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up an ECL controller."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask how to reach the controller."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _normalize(user_input)
            await self.async_set_unique_id(
                f"{data[CONF_HOST]}:{data[CONF_PORT]}:{data[CONF_UNIT_ID]}"
            )
            self._abort_if_unique_id_configured()
            if (error := await _async_probe(self.hass, data)) is None:
                title = data.pop(CONF_NAME)
                return self.async_create_entry(title=title, data=data)
            errors["base"] = error
        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input or {}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change address, port, unit ID or application."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _normalize(user_input)
            title = data.pop(CONF_NAME)
            unique_id = f"{data[CONF_HOST]}:{data[CONF_PORT]}:{data[CONF_UNIT_ID]}"
            if unique_id != entry.unique_id:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
            if (error := await _async_probe(self.hass, data)) is None:
                return self.async_update_reload_and_abort(
                    entry, title=title, data=data, unique_id=unique_id
                )
            errors["base"] = error
        defaults = user_input or {**entry.data, CONF_NAME: entry.title}
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_user_schema(defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> EclModbusOptionsFlow:
        """Return the options flow."""
        return EclModbusOptionsFlow()


class EclModbusOptionsFlow(OptionsFlowWithReload):
    """Poll intervals and the thermostat's room sensor."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the poll intervals."""
        if user_input is not None:
            # Keep the register selection made in the panel.
            options = {
                **self.config_entry.options,
                CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                CONF_SLOW_INTERVAL: int(user_input[CONF_SLOW_INTERVAL]),
            }
            if user_input.get(CONF_ROOM_SENSOR):
                options[CONF_ROOM_SENSOR] = user_input[CONF_ROOM_SENSOR]
            else:
                options.pop(CONF_ROOM_SENSOR, None)
            return self.async_create_entry(data=options)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=5,
                            max=300,
                            unit_of_measurement="s",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_SLOW_INTERVAL,
                        default=options.get(CONF_SLOW_INTERVAL, DEFAULT_SLOW_INTERVAL),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=15,
                            max=3600,
                            unit_of_measurement="s",
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Optional(
                        CONF_ROOM_SENSOR,
                        description={"suggested_value": options.get(CONF_ROOM_SENSOR)},
                    ): EntitySelector(
                        EntitySelectorConfig(
                            domain="sensor", device_class="temperature"
                        )
                    ),
                }
            ),
        )
