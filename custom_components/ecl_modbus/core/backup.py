"""Snapshots of the controller's parameters and how they differ.

A snapshot keeps the decoded value and the raw register word of every
parameter. The raw word matters because the Modbus encoding of values such as
"OFF" is not documented: comparing raw words with the controller's display is
how it gets checked.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import re
from typing import Any

from .registers import Register

KEEP = 20  # snapshots kept per controller


def raw_word(register: Register, value: Any) -> int | None:
    """Return the register word a decoded number came from, or None."""
    if value is None or isinstance(value, (bool, str)):
        return None
    return round(value / register.scale) if register.scale else int(value)


def snapshot(registers: Iterable[Register], values: Mapping[str, Any]) -> dict:
    """Return ``{key: {"value", "raw"}}`` for every parameter that was read."""
    out: dict[str, dict[str, Any]] = {}
    for register in registers:
        value = values.get(register.key)
        out[register.key] = {"value": value, "raw": raw_word(register, value)}
    return out


def _number(text: str | None) -> float | None:
    if text is None:
        return None
    match = re.fullmatch(r"\s*(-?\d+(?:[.,]\d+)?)\s*", text)
    return float(match.group(1).replace(",", ".")) if match else None


def factory_state(register: Register, value: Any) -> str:
    """Compare a value with the manual's factory setting.

    ``same`` or ``changed`` when the factory setting is a number, ``unknown``
    when it is a word such as OFF (its encoding is not documented) or the
    register has no factory setting.
    """
    factory = _number(register.doc_default)
    if factory is None or value is None or isinstance(value, (bool, str)):
        return "unknown"
    return "same" if abs(float(value) - factory) < 1e-6 else "changed"


def compare(
    registers: Iterable[Register],
    current: Mapping[str, Mapping[str, Any]],
    previous: Mapping[str, Mapping[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Return one row per register of ``current`` with the previous value."""
    rows = []
    for register in registers:
        if register.key not in current:
            continue
        entry = current[register.key]
        before = (previous or {}).get(register.key)
        rows.append(
            {
                "key": register.key,
                "pnu": register.pnu,
                "value": entry["value"],
                "raw": entry["raw"],
                "previous": None if before is None else before["value"],
                "changed": before is not None and before["value"] != entry["value"],
                "factory": register.doc_default,
                "factory_state": factory_state(register, entry["value"]),
            }
        )
    return rows
