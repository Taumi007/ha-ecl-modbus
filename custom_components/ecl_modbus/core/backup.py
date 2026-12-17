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
    """Return the register word a decoded value came from, or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        return register.options.index(value) if value in register.options else None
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

    ``same`` or ``changed`` for a number, an OFF or a list entry; ``unknown``
    when the register has no factory setting or it cannot be matched.
    """
    default = register.doc_default
    if default is None or value is None or isinstance(value, bool):
        return "unknown"
    if register.options:
        # Factory "ml,l/h" is the option "ml, l/h".
        options = {o.replace(" ", "").upper(): o for o in register.options}
        factory_option = options.get(default.replace(" ", "").upper())
        if factory_option is None:
            return "unknown"
        return "same" if value == factory_option else "changed"
    if isinstance(value, str):
        return "unknown"
    if default.upper() in ("OFF", "AUS"):
        if register.off_value is None:
            return "unknown"
        return "same" if value == register.off_value else "changed"
    factory = _number(default)
    if factory is None:
        return "unknown"
    return "same" if abs(float(value) - factory) < 1e-6 else "changed"


def _changed(before: Mapping[str, Any] | None, now: Mapping[str, Any]) -> bool:
    """Compare raw words when both have one (decoding may have improved)."""
    if before is None:
        return False
    if before.get("raw") is not None and now.get("raw") is not None:
        return before["raw"] != now["raw"]
    return before["value"] != now["value"]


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
                "changed": _changed(before, entry),
                "factory": register.doc_default,
                "factory_state": factory_state(register, entry["value"]),
                "off": (
                    register.off_value is not None
                    and entry["value"] == register.off_value
                ),
            }
        )
    return rows
