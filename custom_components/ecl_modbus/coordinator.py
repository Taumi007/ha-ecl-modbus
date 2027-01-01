"""Poll the controller and write settings to it."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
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
from .core.codec import encode
from .core.degree_days import DegreeDays
from .core.derived import available, compute_all
from .core.reader import WriteVerifyError, read_values, write_value
from .core.registers import Application, Register
from .core.write_hold import Verdict, WriteHold

if TYPE_CHECKING:
    from .calibration import CalibrationStore
    from .mixer import MixerSampler
    from .parameters import ParameterStore

COMMUNICATION_ERRORS = (ModbusConnectionError, ModbusTimeoutError, ModbusProtocolError)

DEGREE_DAYS_SAVE_INTERVAL = 300.0

type EclConfigEntry = ConfigEntry[EclRuntimeData]


def degree_days_store(
    hass: HomeAssistant, entry: EclConfigEntry
) -> Store[dict[str, Any]]:
    """Where the degree-day state of an entry is kept."""
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.degree_days")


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
        self.hold: WriteHold | None = None
        """Set while a calibration runs: which writes wait or are refused."""
        self.hold_changed: Callable[[], Awaitable[None]] | None = None
        self.degree_days = DegreeDays()
        self._degree_days_store = degree_days_store(hass, entry)
        self._degree_days_saved: float | None = None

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

    async def async_save_degree_days(self) -> None:
        """Write the degree-day state now."""
        if self.tracks_degree_days:
            self._degree_days_saved = time.monotonic()
            await self._degree_days_store.async_save(self.degree_days.as_dict())

    async def _track_degree_days(self, values: dict[str, Any]) -> None:
        if not self.tracks_degree_days:
            return
        now = dt_util.now()
        completed = self.degree_days.update(
            now.date(),
            now.timestamp(),
            values.get("outdoor_temperature"),
            values.get("supply_energy"),
        )
        # Not async_delay_save: every poll would put the write off again.
        if (
            completed
            or self._degree_days_saved is None
            or time.monotonic() - self._degree_days_saved >= DEGREE_DAYS_SAVE_INTERVAL
        ):
            await self.async_save_degree_days()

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
        await self._track_degree_days(merged)
        return merged

    def raise_if_refused(self, register: Register) -> None:
        """Raise if a running calibration does not allow this setting to change."""
        if (
            self.hold is not None
            and self.hold.verdict(register, None, self.data or {}) is Verdict.REFUSE
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="calibration_running"
            )

    def deferred_value(self, key: str) -> float | str | None:
        """The value a setting gets once the running calibration has ended."""
        if self.hold is None or (kept := self.hold.deferred.get(key)) is None:
            return None
        return kept.value

    async def _async_deferred(self, register: Register, value: float | str) -> bool:
        """Keep the write for later if a calibration runs; True if kept."""
        if self.hold is None:
            return False
        self.raise_if_refused(register)
        hold = self.hold
        if hold.verdict(register, value, self.data or {}) is Verdict.DEFER:
            encode(register, value)  # refuse a bad value now, not later
            changed, kept = hold.keep(register.key, value, time.time()), True
        else:
            # The direct write is newer than what was kept for this setting.
            changed, kept = hold.deferred.pop(register.key, None) is not None, False
        if changed:
            if kept:
                LOGGER.info(
                    "Calibration running: %s = %s is written afterwards",
                    register.key,
                    value,
                )
            self.async_update_listeners()
            if self.hold_changed is not None:
                await self.hold_changed()
        return kept

    async def async_write(
        self,
        register: Register,
        value: float | str,
        *,
        bypass_hold: bool = False,
        mark: bool = True,
    ) -> None:
        """Write a setting, check it was taken over and publish the new value.

        While a calibration runs, some writes wait for its end or are refused
        (``core/write_hold.py``); ``bypass_hold`` is for its own writes.
        ``mark`` shows the change in a running measurement.
        """
        try:
            if not bypass_hold and await self._async_deferred(register, value):
                return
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
        if mark:
            for sampler in self.config_entry.runtime_data.samplers.values():
                sampler.note_write(register, actual)
