"""Websocket command the panel reads its structure from."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
import voluptuous as vol

from .calibration import Calibration
from .const import CONF_REGISTERS, DOMAIN
from .core.calibration import DEFAULT_STEP, STEP_RANGE
from .core.mixer import circuit_by_key, circuits_for
from .core.registers import GROUP_ORDER, Kind
from .entity import (
    DEGREE_DAY_SENSORS,
    THERMOSTAT,
    WATER_HEATER,
    entity_keys,
    key_unique_id,
    unique_id_for,
)
from .mixer import MixerSampler

MIXER_PARAMETERS = ("xp", "tn", "runtime", "nz", "min_pulse")

# Entities that are not one register, with their platform and panel group.
EXTRA_ITEMS = (
    (THERMOSTAT, "climate", "circuit_1"),
    (WATER_HEATER, "water_heater", "dhw"),
    *((key, "sensor", "supply") for key in DEGREE_DAY_SENSORS),
)


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_registers)
    websocket_api.async_register_command(hass, ws_set_registers)
    websocket_api.async_register_command(hass, ws_snapshots)
    websocket_api.async_register_command(hass, ws_snapshot_create)
    websocket_api.async_register_command(hass, ws_snapshot_get)
    websocket_api.async_register_command(hass, ws_snapshot_delete)
    websocket_api.async_register_command(hass, ws_mixer_subscribe)
    websocket_api.async_register_command(hass, ws_mixer_parameters)
    websocket_api.async_register_command(hass, ws_mixer_write)
    websocket_api.async_register_command(hass, ws_mixer_calibrate)
    websocket_api.async_register_command(hass, ws_mixer_calibrate_abort)
    websocket_api.async_register_command(hass, ws_mixer_restore)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/get"})
@callback
def ws_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return every loaded controller with its groups and entity IDs."""
    registry = er.async_get(hass)
    controllers = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        application = entry.runtime_data.application
        groups = []
        for group in GROUP_ORDER:
            items = []
            for register in entry.runtime_data.coordinator.registers:
                if register.group is not group:
                    continue
                entity_id = registry.async_get_entity_id(
                    register.kind.value, DOMAIN, unique_id_for(entry, register)
                )
                if entity_id is None:
                    continue
                items.append(
                    {
                        "key": register.key,
                        "kind": register.kind.value,
                        "entity_id": entity_id,
                        "pnu": register.pnu,
                        "writable": register.writable,
                        **(
                            {
                                "min": register.minimum,
                                "max": register.maximum,
                                "step": register.step,
                                "unit": register.unit,
                                "off": register.off_value,
                            }
                            if register.kind is Kind.NUMBER
                            else {}
                        ),
                        **(
                            {"options": list(register.options)}
                            if register.kind is Kind.SELECT
                            else {}
                        ),
                    }
                )
            items.extend(_extra_items(registry, entry, group.value))
            # Thermostat and water heater lead their group.
            items.sort(key=lambda i: i["kind"] not in ("climate", "water_heater"))
            if items:
                groups.append({"key": group.value, "items": items})
        controllers.append(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "application": application.name,
                "groups": groups,
                "mixers": [
                    c.key for c in circuits_for({r.key for r in application.registers})
                ],
            }
        )
    connection.send_result(msg["id"], {"controllers": controllers})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/registers",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_registers(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return every register the application knows and whether it is read."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    application = entry.runtime_data.application
    selected = {r.key for r in entry.runtime_data.coordinator.registers}
    names = await _names(hass, application)
    registers = []
    for group in GROUP_ORDER:
        for register in application.registers:
            if register.group is not group:
                continue
            name = names[register.key]
            registers.append(
                {
                    "key": register.key,
                    "name": name,
                    "group": group.value,
                    "kind": register.kind.value,
                    "pnu": register.pnu,
                    "unit": register.unit,
                    "writable": register.writable,
                    "default": register.polled_by_default,
                    "enabled": register.key in selected,
                    "range": register.doc_range,
                    "factory": register.doc_default,
                    "page": register.doc_page,
                }
            )
    connection.send_result(msg["id"], {"registers": registers})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_registers",
        vol.Required("entry_id"): str,
        vol.Required("registers"): [str],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_registers(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store which registers to read and reload the controller."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    application = entry.runtime_data.application
    if entry.runtime_data.coordinator.hold is not None:
        # The reload would stop the calibration.
        connection.send_error(msg["id"], "busy", "A calibration is running")
        return
    keys = list(dict.fromkeys(msg["registers"]))
    known = {r.key for r in application.registers}
    unknown = [key for key in keys if key not in known]
    if unknown:
        connection.send_error(
            msg["id"], "invalid_format", f"Unknown registers: {', '.join(unknown)}"
        )
        return
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_REGISTERS: keys}
    )
    # Reload so the coordinator reads the new set and entities follow.
    await hass.config_entries.async_reload(entry.entry_id)
    connection.send_result(msg["id"], {"registers": keys})


def _loaded_entry(hass: HomeAssistant, entry_id: str) -> Any:
    """Return the loaded entry of this domain with ``entry_id``, or None."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.entry_id == entry_id:
            return entry
    return None


def _extra_items(
    registry: er.EntityRegistry, entry: Any, group: str
) -> list[dict[str, Any]]:
    """Derived values, thermostat, water heater and degree days of a group."""
    coordinator = entry.runtime_data.coordinator
    present = entity_keys(coordinator)
    wanted = [
        (d.key, d.kind.value) for d in coordinator.derived if d.group.value == group
    ]
    wanted += [(key, kind) for key, kind, g in EXTRA_ITEMS if g == group]
    items = []
    for key, kind in wanted:
        if key not in present:
            continue
        entity_id = registry.async_get_entity_id(
            kind, DOMAIN, key_unique_id(entry, key)
        )
        if entity_id is None:
            continue
        items.append(
            {
                "key": key,
                "kind": kind,
                "entity_id": entity_id,
                "pnu": None,
                "writable": False,
            }
        )
    return items


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/snapshots", vol.Required("entry_id"): str}
)
@websocket_api.require_admin
@callback
def ws_snapshots(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List the parameter snapshots of a controller."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    connection.send_result(
        msg["id"], {"snapshots": entry.runtime_data.parameters.summary()}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/snapshot_create",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_snapshot_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read every parameter once and keep it (reads only)."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    runtime = entry.runtime_data
    try:
        snapshot = await runtime.parameters.async_create(runtime.coordinator)
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "read_failed", str(err))
        return
    connection.send_result(msg["id"], {"id": snapshot["id"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/snapshot_get",
        vol.Required("entry_id"): str,
        vol.Required("snapshot_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_snapshot_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a snapshot compared with the one before and the factory values."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    runtime = entry.runtime_data
    rows = runtime.parameters.rows(runtime.coordinator, msg["snapshot_id"])
    if rows is None:
        connection.send_error(msg["id"], "not_found", "Snapshot not found")
        return
    names = await _names(hass, runtime.application)
    for row in rows:
        register = runtime.application.by_key(row["key"])
        row["name"] = names[row["key"]]
        row["group"] = register.group.value
        row["unit"] = register.unit
        row["range"] = register.doc_range
        row["page"] = register.doc_page
    connection.send_result(msg["id"], {"rows": rows})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/snapshot_delete",
        vol.Required("entry_id"): str,
        vol.Required("snapshot_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_snapshot_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remove a snapshot."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    if not await entry.runtime_data.parameters.async_delete(msg["snapshot_id"]):
        connection.send_error(msg["id"], "not_found", "Snapshot not found")
        return
    connection.send_result(msg["id"], {})


async def _names(hass: HomeAssistant, application: Any) -> dict[str, str]:
    """Display names of every register: catalog names or translations."""
    translations = await async_get_translations(
        hass, hass.config.language, "entity", [DOMAIN]
    )
    return {
        register.key: register.name
        or translations.get(
            f"component.{DOMAIN}.entity.{register.kind.value}.{register.key}.name",
            register.key,
        )
        for register in application.registers
    }


def _sampler(entry: Any, circuit_key: str) -> MixerSampler | None:
    """The sampler of a circuit, created on first use."""
    runtime = entry.runtime_data
    keys = {r.key for r in runtime.application.registers}
    if circuit_key not in {c.key for c in circuits_for(keys)}:
        return None
    if circuit_key not in runtime.samplers:
        runtime.samplers[circuit_key] = MixerSampler(
            entry.runtime_data.coordinator.hass, entry, circuit_by_key(circuit_key)
        )
    return runtime.samplers[circuit_key]


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mixer_subscribe",
        vol.Required("entry_id"): str,
        vol.Required("circuit"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_mixer_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read a circuit every second while subscribed (reads only)."""
    entry = _loaded_entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Controller not loaded")
        return
    sampler = _sampler(entry, msg["circuit"])
    if sampler is None:
        connection.send_error(msg["id"], "not_found", "Unknown circuit")
        return

    @callback
    def forward(message: dict[str, Any]) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], message))

    connection.send_result(msg["id"])
    # The first sample is read on the next loop turn, after this state.
    connection.subscriptions[msg["id"]] = sampler.add_listener(forward)
    forward(sampler.state())
    if not sampler.parameters:
        try:
            await sampler.async_read_parameters()
        except HomeAssistantError as err:
            forward({"type": "error", "message": str(err)})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mixer_parameters",
        vol.Required("entry_id"): str,
        vol.Required("circuit"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_mixer_parameters(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read the control parameters of a circuit again."""
    entry = _loaded_entry(hass, msg["entry_id"])
    sampler = None if entry is None else _sampler(entry, msg["circuit"])
    if sampler is None:
        connection.send_error(msg["id"], "not_found", "Unknown controller or circuit")
        return
    try:
        await sampler.async_read_parameters()
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "read_failed", str(err))
        return
    connection.send_result(
        msg["id"],
        {
            "parameters": sampler.parameters,
            "calibration": _calibration_state(entry, sampler),
        },
    )


def _calibration_state(entry: Any, sampler: MixerSampler) -> dict[str, Any] | None:
    """The running calibration of a circuit, else its last result."""
    if sampler.calibration is not None and sampler.calibration.running:
        return sampler.calibration.as_dict()
    return entry.runtime_data.calibration_store.last.get(sampler.circuit.key)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mixer_write",
        vol.Required("entry_id"): str,
        vol.Required("circuit"): str,
        vol.Required("parameter"): vol.In(MIXER_PARAMETERS),
        vol.Required("value"): vol.Coerce(float),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_mixer_write(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Back up all parameters, then write one control parameter.

    Only sent after the user confirmed the value in the panel.
    """
    entry = _loaded_entry(hass, msg["entry_id"])
    sampler = None if entry is None else _sampler(entry, msg["circuit"])
    if sampler is None:
        connection.send_error(msg["id"], "not_found", "Unknown controller or circuit")
        return
    runtime = entry.runtime_data
    register = runtime.application.by_key(
        sampler.circuit.parameter_keys[msg["parameter"]]
    )
    value = msg["value"]
    if register.scale >= 1:
        value = round(value)
    try:
        runtime.coordinator.raise_if_refused(register)
        snapshot = await runtime.parameters.async_create(runtime.coordinator)
        await runtime.coordinator.async_write(register, value)
        await sampler.async_read_parameters()
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "write_failed", str(err))
        return
    connection.send_result(
        msg["id"],
        {"parameters": sampler.parameters, "snapshot_id": snapshot["id"]},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mixer_calibrate",
        vol.Required("entry_id"): str,
        vol.Required("circuit"): str,
        vol.Optional("step", default=DEFAULT_STEP): vol.All(
            vol.Coerce(float), vol.Range(min=STEP_RANGE[0], max=STEP_RANGE[1])
        ),
        vol.Optional("suggest_only", default=False): bool,
    }
)
@websocket_api.require_admin
@callback
def ws_mixer_calibrate(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start an automatic calibration (the user confirmed it in the panel)."""
    entry = _loaded_entry(hass, msg["entry_id"])
    sampler = None if entry is None else _sampler(entry, msg["circuit"])
    if sampler is None:
        connection.send_error(msg["id"], "not_found", "Unknown controller or circuit")
        return
    runtime = entry.runtime_data
    busy = any(
        s.calibration is not None and s.calibration.running
        for s in runtime.samplers.values()
    )
    if busy or runtime.calibration_store.active or runtime.coordinator.hold:
        connection.send_error(msg["id"], "busy", "A calibration is already running")
        return
    calibration = Calibration(
        hass, entry, sampler, step=msg["step"], suggest_only=msg["suggest_only"]
    )
    sampler.calibration = calibration
    calibration.start()
    connection.send_result(msg["id"], {"calibration": calibration.as_dict()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mixer_calibrate_abort",
        vol.Required("entry_id"): str,
        vol.Required("circuit"): str,
    }
)
@websocket_api.require_admin
@callback
def ws_mixer_calibrate_abort(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Stop a calibration; it restores the original values itself."""
    entry = _loaded_entry(hass, msg["entry_id"])
    sampler = None if entry is None else _sampler(entry, msg["circuit"])
    if sampler is None or sampler.calibration is None:
        connection.send_error(msg["id"], "not_found", "No calibration")
        return
    sampler.calibration.abort()
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/mixer_restore",
        vol.Required("entry_id"): str,
        vol.Required("circuit"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_mixer_restore(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Write back Xp and Tn as they were before the last calibration."""
    entry = _loaded_entry(hass, msg["entry_id"])
    sampler = None if entry is None else _sampler(entry, msg["circuit"])
    if sampler is None:
        connection.send_error(msg["id"], "not_found", "Unknown controller or circuit")
        return
    runtime = entry.runtime_data
    last = runtime.calibration_store.last.get(sampler.circuit.key) or {}
    original = last.get("original") or {}
    if not {"xp", "tn"} <= original.keys() or (runtime.coordinator.hold is not None):
        connection.send_error(msg["id"], "not_found", "Nothing to restore")
        return
    try:
        await runtime.parameters.async_create(runtime.coordinator)
        for name in ("xp", "tn"):
            register = runtime.application.by_key(sampler.circuit.parameter_keys[name])
            await runtime.coordinator.async_write(register, original[name])
        await sampler.async_read_parameters()
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "write_failed", str(err))
        return
    last["restored"] = True
    await runtime.calibration_store.async_save()
    connection.send_result(msg["id"], {"parameters": sampler.parameters})
