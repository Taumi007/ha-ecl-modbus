"""Tests for the sidebar panel's files, and the data of its screenshots."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.ecl_modbus.const import CONF_REGISTERS
from custom_components.ecl_modbus.core.applications import APPLICATIONS
from custom_components.ecl_modbus.core.mixer import Sample, analyse

ROOT = Path(__file__).parent.parent / "custom_components/ecl_modbus"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_modules_are_served_with_the_version(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_client: ClientSessionGenerator,
) -> None:
    """Every module the panel imports is served below the versioned path."""
    await _setup(hass, config_entry)
    panel = hass.data["frontend_panels"]["ecl-modbus"]
    url = panel.config["_panel_custom"]["module_url"]
    base, name = url.rsplit("/", 1)
    version = json.loads((ROOT / "manifest.json").read_text())["version"]
    assert base.endswith(f"/{version}")

    client = await hass_client()
    todo, seen = [name], set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        answer = await client.get(f"{base}/{name}")
        assert answer.status == 200, name
        text = await answer.text()
        todo += re.findall(r"""(?:from|import\()\s*"\./([\w.-]+)\"""", text)
    assert seen == {path.name for path in (ROOT / "frontend").glob("*.js")}


def _mixer_event() -> dict[str, Any]:
    """Fifteen minutes of a slightly oscillating circuit."""
    samples = [
        Sample(
            t=1_790_000_000.0 + t,
            flow=round(41 + 1.6 * math.sin(t / 40), 2),
            target=41.0,
            opening=t % 125 in range(95, 99),
            closing=t % 125 in range(35, 38),
        )
        for t in range(900)
    ]
    parameters = {"xp": 18, "tn": 240, "runtime": 120, "nz": 1, "min_pulse": 20}
    return {
        "type": "init",
        "started": samples[0].t,
        "parameters": parameters,
        "analysis": analyse(samples, parameters),
        "samples": [
            {
                "t": s.t,
                "flow": s.flow,
                "target": s.target,
                "open": s.opening,
                "close": s.closing,
            }
            for s in samples
        ],
    }


async def test_panel_commands(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    patch_modbus,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The commands the panel opens its tabs with answer.

    With UI_DUMP=1 the answers become the data of the screenshots (tests/ui).
    """
    registers = APPLICATIONS["p330_15"].registers
    extra = {"param_11184", "param_11185", "param_11177", "param_12185", "param_15184"}
    keys = [r.key for r in registers if r.polled_by_default or r.key in extra]
    patch_modbus.holding.update(
        {r.address: 20 for r in registers if r.key.startswith("param_")}
    )
    entry = MockConfigEntry(
        domain=config_entry.domain,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data=dict(config_entry.data),
        options={CONF_REGISTERS: keys},
    )
    await _setup(hass, entry)
    client = await hass_ws_client(hass)

    async def ws(command: str, **data: Any) -> Any:
        await client.send_json_auto_id({"type": f"ecl_modbus/{command}", **data})
        answer = await client.receive_json()
        assert answer["success"], answer
        return answer["result"]

    target = {"entry_id": entry.entry_id}
    await ws("snapshot_create", **target)
    patch_modbus.holding[11183] = 60
    snapshot = (await ws("snapshot_create", **target))["id"]
    answers = {
        "get": await ws("get"),
        "registers": await ws("registers", **target),
        "snapshots": await ws("snapshots", **target),
        "snapshot_get": await ws("snapshot_get", **target, snapshot_id=snapshot),
        "mixer_parameters": await ws("mixer_parameters", **target, circuit="circuit_1"),
    }
    items = {
        item["key"]
        for group in answers["get"]["controllers"][0]["groups"]
        for item in group["items"]
    }
    assert extra & {r.key for r in registers} <= items

    if os.environ.get("UI_DUMP"):
        dump = {
            "answers": answers,
            "mixer": _mixer_event(),
            "states": {s.entity_id: s.as_dict() for s in hass.states.async_all()},
        }
        path = Path(__file__).parent / "ui" / "data.json"
        path.write_text(json.dumps(dump, default=str))
