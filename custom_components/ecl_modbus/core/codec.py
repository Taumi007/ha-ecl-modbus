"""Turn register words into values and back."""

from __future__ import annotations

from .registers import DataType, Kind, Register

# 32-bit values put the high word first, as the YAML hub did by default.


def _to_raw(register: Register, words: list[int]) -> int:
    if len(words) != register.count:
        raise ValueError(
            f"{register.key}: expected {register.count} words, got {len(words)}"
        )
    if register.count == 2:
        raw = (words[0] << 16) | words[1]
        if register.data_type is DataType.INT32 and raw & 0x8000_0000:
            raw -= 1 << 32
        return raw
    raw = words[0]
    if register.data_type is DataType.INT16 and raw & 0x8000:
        raw -= 1 << 16
    return raw


def decode(register: Register, words: list[int]) -> float | int | bool | str | None:
    """Return the value for the entity of ``register``.

    A select gets its option key, or ``None`` for a raw value it has no option
    for; a binary sensor gets a bool; sensors and numbers get the scaled value.
    """
    raw = _to_raw(register, words)
    if register.kind is Kind.BINARY_SENSOR:
        # Bit 0, as Home Assistant's modbus binary_sensor reads a register.
        # PNU 11052 reports other bits too; their meaning is not documented here.
        return bool(raw & 1)
    if register.kind is Kind.SELECT:
        return register.options[raw] if 0 <= raw < len(register.options) else None
    value = raw * register.scale
    if register.scale == 1:
        return raw
    if register.precision is not None:
        return round(value, register.precision)
    return value


def encode(register: Register, value: float | str) -> list[int]:
    """Return the words to write for ``value``.

    Raises ``ValueError`` for a register that is not writable, a value outside
    the register's range, or an unknown select option.
    """
    if not register.writable:
        raise ValueError(f"{register.key} is not writable")
    if register.kind is Kind.SELECT:
        if value not in register.options:
            raise ValueError(f"{register.key}: unknown option {value!r}")
        raw = register.options.index(str(value))
    else:
        number = float(value)
        assert register.minimum is not None and register.maximum is not None
        if not register.minimum <= number <= register.maximum:
            raise ValueError(
                f"{register.key}: {number} is outside "
                f"{register.minimum}..{register.maximum}"
            )
        raw = round(number / register.scale)

    if register.count == 2:
        if register.data_type is DataType.UINT32 and raw < 0:
            raise ValueError(f"{register.key}: negative value for uint32")
        raw &= 0xFFFF_FFFF
        return [(raw >> 16) & 0xFFFF, raw & 0xFFFF]
    if register.data_type is DataType.UINT16 and not 0 <= raw <= 0xFFFF:
        raise ValueError(f"{register.key}: {raw} does not fit uint16")
    if register.data_type is DataType.INT16 and not -0x8000 <= raw <= 0x7FFF:
        raise ValueError(f"{register.key}: {raw} does not fit int16")
    return [raw & 0xFFFF]
