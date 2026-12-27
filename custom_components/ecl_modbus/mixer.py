"""Measuring mode of the mixer workshop.

While at least one panel listens, a sampler reads flow, flow target and the
two valve relays of one circuit every second and sends each sample with a
fresh analysis. It only reads; the coordinator keeps polling as before.
Sampling stops when the last listener leaves, the entry unloads or the time
limit is reached; a running calibration keeps it going past the limit.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from modbus_connection import ModbusExceptionError

from .const import LOGGER
from .coordinator import COMMUNICATION_ERRORS
from .core.mixer import MixerCircuit, Sample, analyse
from .core.reader import read_values
from .core.registers import Register

if TYPE_CHECKING:
    from .coordinator import EclConfigEntry

INTERVAL = 1.0
MAX_SECONDS = 3600
"""A measurement stops on its own after an hour."""
MAX_SAMPLES = int(MAX_SECONDS / INTERVAL) + 10
MAX_ERRORS = 10
"""Consecutive failed reads that end a measurement."""

type Listener = Callable[[dict[str, Any]], None]


class MixerSampler:
    """Reads one circuit every second for its listeners."""

    def __init__(
        self, hass: HomeAssistant, entry: EclConfigEntry, circuit: MixerCircuit
    ) -> None:
        """Set up the sampler; reading starts with the first listener."""
        self.hass = hass
        self.entry = entry
        self.circuit = circuit
        application = entry.runtime_data.application
        self._registers = tuple(application.by_key(k) for k in circuit.sample_keys)
        self._param_registers = {
            name: application.by_key(key)
            for name, key in circuit.parameter_keys.items()
        }
        self.parameters: dict[str, float | None] = {}
        self.samples: deque[Sample] = deque(maxlen=MAX_SAMPLES)
        self.analysis: dict[str, Any] = {}
        self.marks: list[dict[str, Any]] = []
        """Settings written during the measurement, shown in the chart."""
        self.started: float | None = None
        self._listeners: list[Listener] = []
        self._keep_alive: set[Listener] = set()
        self._task: asyncio.Task[None] | None = None
        self.calibration: Any = None
        """The running or last ``Calibration`` of this circuit, if any."""

    @property
    def running(self) -> bool:
        """Whether the sampler is reading."""
        return self._task is not None and not self._task.done()

    def state(self) -> dict[str, Any]:
        """Everything a new listener needs."""
        return {
            "type": "init",
            "circuit": self.circuit.key,
            "interval": INTERVAL,
            "max_seconds": MAX_SECONDS,
            "started": self.started,
            "parameters": self.parameters,
            "samples": [s.as_dict() for s in self.samples],
            "marks": self.marks,
            "analysis": self.analysis,
            "calibration": self.calibration.as_dict() if self.calibration else None,
        }

    async def async_read_parameters(self) -> None:
        """Read the control parameters of the circuit."""
        values = await self.entry.runtime_data.coordinator.async_read_parameters(
            tuple(self._param_registers.values())
        )
        self.parameters = {
            name: values.get(register.key)
            for name, register in self._param_registers.items()
        }
        self.analysis = analyse(list(self.samples), self.parameters, INTERVAL)
        self._send({"type": "parameters", "parameters": self.parameters})

    @callback
    def add_listener(
        self, listener: Listener, *, keep_alive: bool = False
    ) -> Callable[[], None]:
        """Add a listener; start reading if needed. Returns the remover.

        A ``keep_alive`` listener (a calibration) lifts the time limit.
        """
        self._listeners.append(listener)
        if keep_alive:
            self._keep_alive.add(listener)
        if not self.running:
            self.samples.clear()
            self.marks = []
            self.analysis = {}
            self.started = time.time()
            self._task = self.entry.async_create_background_task(
                self.hass,
                self._run(),
                f"ecl_modbus mixer {self.circuit.key}",
                eager_start=False,
            )

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)
            self._keep_alive.discard(listener)
            if not self._listeners:
                self.stop()

        return remove

    @callback
    def stop(self) -> None:
        """Stop reading."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._task = None

    @callback
    def close(self) -> None:
        """Stop for good (entry unloads) and tell the listeners."""
        self.stop()
        self._send({"type": "stopped", "reason": "unloaded"})
        self._listeners.clear()

    @callback
    def note_write(self, register: Register, value: Any) -> None:
        """Mark a written setting in the running measurement."""
        if not self.running:
            return
        names = {key: name for name, key in self.circuit.parameter_keys.items()}
        mark = {
            "t": time.time(),
            "key": names.get(register.key, register.key),
            "pnu": register.pnu,
            "value": value,
        }
        self.marks.append(mark)
        self._send({"type": "mark", "mark": mark})

    def broadcast(self, message: dict[str, Any]) -> None:
        """Send a message to every listener."""
        self._send(message)

    def _send(self, message: dict[str, Any]) -> None:
        for listener in list(self._listeners):
            listener(message)

    async def _run(self) -> None:
        unit = self.entry.runtime_data.coordinator.unit
        errors = 0
        reason = "limit"
        start = time.monotonic()
        next_at = start
        while self._keep_alive or time.monotonic() - start < MAX_SECONDS:
            try:
                values = await read_values(
                    unit, self._registers, rejected=(ModbusExceptionError,)
                )
            except COMMUNICATION_ERRORS as err:
                errors += 1
                LOGGER.debug("Mixer sample failed: %s", err)
                if errors >= MAX_ERRORS:
                    reason = "errors"
                    break
            else:
                errors = 0
                sample = Sample(
                    t=time.time(),
                    flow=values.get(self.circuit.flow),
                    target=values.get(self.circuit.target),
                    opening=values.get(self.circuit.opening),
                    closing=values.get(self.circuit.closing),
                )
                self.samples.append(sample)
                self.analysis = analyse(list(self.samples), self.parameters, INTERVAL)
                self._send(
                    {
                        "type": "sample",
                        "sample": sample.as_dict(),
                        "analysis": self.analysis,
                    }
                )
            next_at += INTERVAL
            delay = next_at - time.monotonic()
            if delay < 0:
                # Reads took longer than the interval: carry on from now.
                next_at = time.monotonic()
                delay = 0
            await asyncio.sleep(delay)
        self._send({"type": "stopped", "reason": reason})
        self._task = None
