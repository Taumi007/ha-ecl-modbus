"""Read and write registers through anything shaped like a Modbus unit.

The unit is duck typed (``read_holding_registers``, ``write_register``,
``write_registers``), so tests pass an in-memory double and Home Assistant
passes the ``ModbusUnit`` it borrows from the ``modbus`` integration.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import math
from typing import Any, Protocol

from .codec import decode, encode
from .registers import Kind, Register


class UnitLike(Protocol):
    """The part of ``modbus_connection.ModbusUnit`` this module uses."""

    async def read_holding_registers(self, address: int, count: int) -> list[int]:
        """Read ``count`` holding registers from ``address``."""

    async def write_register(self, address: int, value: int) -> None:
        """Write one holding register."""

    async def write_registers(self, address: int, values: list[int]) -> None:
        """Write consecutive holding registers."""


@dataclass(frozen=True)
class Block:
    """Registers that are read with one request."""

    address: int
    count: int
    registers: tuple[Register, ...]


class WriteVerifyError(Exception):
    """The controller holds another value than the one just written."""

    def __init__(self, register: Register, wanted: Any, actual: Any) -> None:
        self.register = register
        self.wanted = wanted
        self.actual = actual
        super().__init__(
            f"{register.key}: wrote {wanted!r}, controller reports {actual!r}"
        )


def plan_blocks(registers: Iterable[Register], max_count: int = 16) -> list[Block]:
    """Group registers into reads of consecutive addresses.

    Only registers that touch each other are merged: reading an address that is
    not in the map could make the controller refuse the whole request.
    """
    ordered = sorted(registers, key=lambda r: r.address)
    blocks: list[Block] = []
    current: list[Register] = []
    for register in ordered:
        if current:
            start = current[0].address
            end = current[-1].address + current[-1].count
            if register.address == end and end + register.count - start <= max_count:
                current.append(register)
                continue
            if register.address < end:
                # Same address read twice (or overlapping): read it on its own.
                blocks.append(_block(current))
                current = [register]
                continue
            blocks.append(_block(current))
        current = [register]
    if current:
        blocks.append(_block(current))
    return blocks


def _block(registers: list[Register]) -> Block:
    start = registers[0].address
    end = registers[-1].address + registers[-1].count
    return Block(start, end - start, tuple(registers))


async def read_values(
    unit: UnitLike,
    registers: Sequence[Register],
    *,
    rejected: tuple[type[BaseException], ...] = (),
    max_count: int = 16,
) -> dict[str, Any]:
    """Read ``registers`` and return their decoded values by key.

    A block the controller refuses with one of the ``rejected`` exceptions is
    read again register by register; a register it still refuses reads as
    ``None``. Every other error (connection lost, timeout) propagates.
    """
    values: dict[str, Any] = {}
    for block in plan_blocks(registers, max_count):
        try:
            words = await unit.read_holding_registers(block.address, block.count)
        except rejected:
            if len(block.registers) == 1:
                values[block.registers[0].key] = None
                continue
            values.update(
                await read_values(unit, block.registers, rejected=rejected, max_count=1)
            )
            continue
        for register in block.registers:
            offset = register.address - block.address
            values[register.key] = decode(
                register, words[offset : offset + register.count]
            )
    return values


async def write_value(unit: UnitLike, register: Register, value: float | str) -> Any:
    """Write ``value``, read it back and return what the controller holds.

    Raises ``ValueError`` before anything is sent if the value is not allowed,
    and ``WriteVerifyError`` if the read-back differs from what was written.
    """
    words = encode(register, value)
    if len(words) == 1:
        await unit.write_register(register.address, words[0])
    else:
        await unit.write_registers(register.address, words)
    actual = decode(
        register, await unit.read_holding_registers(register.address, register.count)
    )
    if not _same(register, value, actual):
        raise WriteVerifyError(register, value, actual)
    return actual


def _same(register: Register, wanted: Any, actual: Any) -> bool:
    if register.kind is Kind.SELECT:
        return wanted == actual
    if actual is None:
        return False
    return math.isclose(float(wanted), float(actual), abs_tol=register.scale / 2)
