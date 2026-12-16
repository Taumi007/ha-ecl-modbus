"""Poll the controller and write settings to it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from modbus_connection import (
    ModbusConnectionError,
    ModbusExceptionError,
    ModbusProtocolError,
    ModbusTimeoutError,
    ModbusUnit,
)

from .const import (
    CONF_REGISTERS,
    CONF_SCAN_INTERVAL,
    CONF_SLOW_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLOW_INTERVAL,
    DOMAIN,
    LOGGER,
)
from .core.reader import WriteVerifyError, read_values, write_value
from .core.registers import Application, Register

COMMUNICATION_ERRORS = (ModbusConnectionError, ModbusTimeoutError, ModbusProtocolError)

type EclConfigEntry = ConfigEntry[EclRuntimeData]


@dataclass
class EclRuntimeData:
    """What a loaded entry keeps."""

    coordinator: EclCoordinator
    application: Application


class EclCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Read every register of the application on a fast and a slow cycle."""

    config_entry: EclConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: EclConfigEntry,
        unit: ModbusUnit,
        application: Application,
    ) -> None:
        """Set up the coordinator."""
        options = entry.options
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(
                seconds=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.unit = unit
        self.application = application
        self._slow_interval = options.get(CONF_SLOW_INTERVAL, DEFAULT_SLOW_INTERVAL)
        self._last_slow: float | None = None
        self.registers = application.selected(options.get(CONF_REGISTERS))
        """The registers the user chose to read (defaults until they choose)."""
        self._fast = tuple(r for r in self.registers if not r.slow)
        self._slow = tuple(r for r in self.registers if r.slow)

    async def _async_update_data(self) -> dict[str, Any]:
        registers: tuple[Register, ...] = self._fast
        now = time.monotonic()
        read_slow = self._last_slow is None or now - self._last_slow >= (
            self._slow_interval
        )
        if read_slow:
            registers = self._fast + self._slow
        try:
            values = await read_values(
                self.unit, registers, rejected=(ModbusExceptionError,)
            )
        except COMMUNICATION_ERRORS as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err
        if read_slow:
            self._last_slow = now
        return {**(self.data or {}), **values}

    async def async_write(self, register: Register, value: float | str) -> None:
        """Write a setting, check it was taken over and publish the new value."""
        try:
            actual = await write_value(self.unit, register, value)
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="invalid_value",
                translation_placeholders={"error": str(err)},
            ) from err
        except WriteVerifyError as err:
            await self.async_request_refresh()
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_not_taken",
                translation_placeholders={
                    "wanted": str(err.wanted),
                    "actual": str(err.actual),
                },
            ) from err
        except (*COMMUNICATION_ERRORS, ModbusExceptionError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        LOGGER.info(
            "Wrote %s (PNU %s) = %s on %s",
            register.key,
            register.pnu,
            actual,
            self.config_entry.title,
        )
        self.async_set_updated_data({**(self.data or {}), register.key: actual})
