"""Poll the controller and write settings to it."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import time
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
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
from .core.degree_days import DegreeDays
from .core.derived import available, compute_all
from .core.reader import WriteVerifyError, read_values, write_value
from .core.registers import Application, Register

if TYPE_CHECKING:
    from .calibration import CalibrationStore
    from .mixer import MixerSampler
    from .parameters import ParameterStore

COMMUNICATION_ERRORS = (ModbusConnectionError, ModbusTimeoutError, ModbusProtocolError)

type EclConfigEntry = ConfigEntry[EclRuntimeData]


@dataclass
class EclRuntimeData:
    """What a loaded entry keeps."""

    coordinator: EclCoordinator
    application: Application
    parameters: ParameterStore
    calibration_store: CalibrationStore
    samplers: dict[str, MixerSampler] = field(default_factory=dict)
    """Mixer workshop samplers by circuit, created on first use."""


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
        self.derived = available(r.key for r in self.registers)
        """Values computed from the selected registers."""
        self.degree_days = DegreeDays()
        self._degree_days_store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}.degree_days"
        )

    @property
    def tracks_degree_days(self) -> bool:
        """Whether outdoor temperature and heat meter are both read."""
        keys = {r.key for r in self.registers}
        return {"outdoor_temperature", "supply_energy"} <= keys

    async def _async_setup(self) -> None:
        """Restore the degree-day state before the first read."""
        stored = await self._degree_days_store.async_load()
        self.degree_days = DegreeDays(stored)

    def _with_derived(self, values: dict[str, Any]) -> dict[str, Any]:
        return {**values, **compute_all(self.derived, values)}

    def _track_degree_days(self, values: dict[str, Any]) -> None:
        if not self.tracks_degree_days:
            return
        now = dt_util.now()
        self.degree_days.update(
            now.date(),
            now.timestamp(),
            values.get("outdoor_temperature"),
            values.get("supply_energy"),
        )
        self._degree_days_store.async_delay_save(self.degree_days.as_dict, 300)

    async def async_read_parameters(
        self, registers: tuple[Register, ...]
    ) -> dict[str, Any]:
        """Read ``registers`` once, whether they are selected or not."""
        try:
            return await read_values(
                self.unit, registers, rejected=(ModbusExceptionError,)
            )
        except COMMUNICATION_ERRORS as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err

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
        merged = self._with_derived({**(self.data or {}), **values})
        self._track_degree_days(merged)
        return merged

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
        self.async_set_updated_data(
            self._with_derived({**(self.data or {}), register.key: actual})
        )
