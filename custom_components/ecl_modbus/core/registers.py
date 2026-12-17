"""Register descriptions for ECL Comfort applications.

Pure Python: nothing in ``core`` imports Home Assistant, so the register maps,
the codec and the reader can be unit tested on their own.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Kind(StrEnum):
    """Which kind of entity a register becomes."""

    SENSOR = "sensor"
    BINARY_SENSOR = "binary_sensor"
    SELECT = "select"
    NUMBER = "number"


class DataType(StrEnum):
    """How the words of a register are interpreted."""

    INT16 = "int16"
    UINT16 = "uint16"
    INT32 = "int32"
    UINT32 = "uint32"


class Group(StrEnum):
    """The part of the plant a register belongs to (one panel section each)."""

    GENERAL = "general"
    SUPPLY = "supply"
    MASTER = "master"
    CIRCUIT_1 = "circuit_1"
    DHW = "dhw"


GROUP_ORDER: tuple[Group, ...] = (
    Group.GENERAL,
    Group.SUPPLY,
    Group.MASTER,
    Group.CIRCUIT_1,
    Group.DHW,
)


@dataclass(frozen=True, kw_only=True)
class Register:
    """One value of the controller.

    ``address`` is the zero-based protocol address that goes on the wire.
    Danfoss documents parameter numbers (PNU), which are one higher.
    """

    key: str
    address: int
    kind: Kind
    group: Group
    data_type: DataType = DataType.INT16
    scale: float = 1.0
    precision: int | None = None
    unit: str | None = None
    device_class: str | None = None
    state_class: str | None = None
    icon: str | None = None
    slow: bool = False
    """Read on the slow cycle only (values that change slowly)."""
    options: tuple[str, ...] = ()
    """Select options; the raw value is the option's index."""
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    off_raw: int | None = None
    """Raw value meaning OFF for a number whose range starts with OFF.

    Checked on an ECL Comfort 310 (P330): OFF is one step below the lowest
    documented value, e.g. 9 for "OFF, 10 bis 59".
    """
    polled_by_default: bool = True
    """Read and shown as an entity unless the user changes the selection."""
    name: str | None = None
    """Fixed name (catalog parameters); curated registers use translations."""
    doc_range: str | None = None
    """Setting range as the Danfoss manual gives it."""
    doc_default: str | None = None
    """Factory setting as the Danfoss manual gives it."""
    doc_page: int | None = None
    """Page of the Danfoss manual that describes the parameter."""

    @property
    def pnu(self) -> int:
        """The Danfoss parameter number of this register."""
        return self.address + 1

    @property
    def count(self) -> int:
        """How many 16-bit words the register spans."""
        return 2 if self.data_type in (DataType.INT32, DataType.UINT32) else 1

    @property
    def writable(self) -> bool:
        """Whether the user may change this value."""
        return self.kind in (Kind.SELECT, Kind.NUMBER)

    @property
    def off_value(self) -> float | None:
        """The scaled value meaning OFF, or None."""
        if self.off_raw is None:
            return None
        return round(self.off_raw * self.scale, 6)


@dataclass(frozen=True, kw_only=True)
class Application:
    """The register map of one ECL application key, such as P330.15."""

    key: str
    name: str
    registers: tuple[Register, ...]
    probe_address: int
    """A register every controller with this application answers; read by setup."""

    def by_key(self, key: str) -> Register:
        """Return the register with this key."""
        for register in self.registers:
            if register.key == key:
                return register
        raise KeyError(key)

    def default_keys(self) -> frozenset[str]:
        """Keys of the registers read when the user selected nothing."""
        return frozenset(r.key for r in self.registers if r.polled_by_default)

    def selected(self, keys: Iterable[str] | None) -> tuple[Register, ...]:
        """Return the registers to read for a stored selection.

        ``None`` means the defaults; unknown keys (from an older map) are ignored.
        """
        wanted = self.default_keys() if keys is None else frozenset(keys)
        return tuple(r for r in self.registers if r.key in wanted)

    def validate(self) -> None:
        """Raise ``ValueError`` if the map is inconsistent."""
        keys: set[str] = set()
        for register in self.registers:
            if register.key in keys:
                raise ValueError(f"duplicate key {register.key}")
            keys.add(register.key)
            if register.kind is Kind.SELECT and not register.options:
                raise ValueError(f"select {register.key} has no options")
            if register.kind is Kind.NUMBER and (
                register.minimum is None
                or register.maximum is None
                or register.step is None
            ):
                raise ValueError(f"number {register.key} needs minimum/maximum/step")
            if register.address < 0 or register.address > 0xFFFF:
                raise ValueError(f"register {register.key} has a bad address")
        addresses: dict[int, str] = {}
        for register in self.registers:
            for address in range(register.address, register.address + register.count):
                if address in addresses:
                    raise ValueError(
                        f"{register.key} overlaps {addresses[address]} at {address}"
                    )
                addresses[address] = register.key
