# Danfoss ECL Comfort (Modbus) for Home Assistant

A custom integration for Danfoss ECL Comfort controllers that reads and changes
them over Modbus TCP, locally, without the cloud. It uses the shared Modbus
connection that Home Assistant provides since 2026.9, so the controller shows
up under **Settings → Connectivity → Modbus** and can share its connection with
other integrations.

Status: beta, built and tested for an **ECL Comfort 310 with
application P330.15**. The register map comes from a configuration that ran on
such a controller; other applications can be added as register maps.

## What you get

- Setup in the UI: host, port, unit ID and application key.
- Sensors: outdoor temperature, flow/return temperatures and targets, district
  heating supply (flow rate, power, energy for the Energy dashboard).
- Binary sensors: pumps, valve (mixer) opening/closing; hot water priority setting (off by default).
- Selects: operating mode of heating circuit 1 and hot water
  (manual, scheduled, constant comfort, constant setback, frost protection).
- Numbers: comfort and setback room temperature, heat curve, hot water target.
- A sidebar panel **ECL** that shows the plant per section and lets you change
  modes and settings, with a confirmation step before anything is written.
  Same look as the panel of ha-vaillant-ebusd: overview tiles, then tabs for
  heating, hot water and district heating.
  It works in the Home Assistant iPhone app.
- A thermostat for heating circuit 1 (`climate`): presets are the
  controller's modes, the target is the comfort setpoint (setback setpoint in
  constant setback), off is frost protection. The room temperature comes from
  a sensor you choose in the options. The `reason` attribute says why the
  circuit does what it does.
- A water heater for hot water: tank temperature, setpoint, modes.
- Computed sensors: temperature spreads, flow deviation from target,
  supply power calculated from flow rate and spread (to check the heat
  meter), return limit active, and heating degree days (HGT 20/12) with the
  heat used per degree day of the previous day.
- Parameter backups: a button and the panel's **Sicherung** tab read every
  parameter once and keep up to 20 snapshots in Home Assistant, compared
  with the previous snapshot and the factory settings. Backups only read.
- Mixer workshop (panel tab **Mischer**, administrators) for heating
  circuit 1 and the master circuit: a measuring mode reads flow, flow target
  and the valve relays every second (up to an hour, only while the tab is
  open) and draws them with the neutral zone and the valve pulses. It works
  out the control quality (time in the neutral zone, mean and largest
  deviation, oscillation period and amplitude, valve pulses per hour,
  direction changes, valve travel) and gives an assessment with suggested
  values for Xp, Tn or Nz following the Danfoss manual (pp. 94-96).
  Calculators for the valve run time (seat or ball valve) and for the fine
  tuning by critical oscillation (Tn = 0.85 x period, Xp = 2.2 x Xp).
  Writing a suggested or edited value asks for confirmation and takes a
  parameter backup first.
- Automatic calibration (same tab): one click (and a confirmation) starts a
  run in Home Assistant that raises the flow target by a step (3, 4 or 6 K,
  by setting the minimum flow temperature above it), watches the response
  (dead time, rise, overshoot, settling, oscillation), adjusts Xp and Tn,
  steps back by restoring the minimum flow temperature, watches again and
  adjusts again; at most four steps. It stops and sets everything back when
  the pump stops, a hot water charge starts, the circuit leaves automatic
  mode or the target moves for another reason. The original values are kept
  in `.storage`, so a run cut off by a restart is set back at the next start;
  reloading, disabling or removing the integration sets them back first.
  A notification reports the result; the old Xp/Tn can be restored with one
  button. "Suggest only" leaves Xp and Tn untouched.
  While it runs, changes of the circuit's setpoints, heat curve and mode from
  anywhere in Home Assistant wait and are written at the end (the last value
  counts; the number/select shows it as `deferred_value`, the thermostat as
  `deferred_temperature` and `deferred_preset_mode`). Frost protection
  and manual mode apply at once and stop the run; other settings of the
  heating and master circuits are refused. Changes made at the controller
  itself cannot be held back. A plain measurement holds nothing back but marks
  the changes in the chart.
- The full parameter list of P330.15 (106 settings from the Danfoss manual)
  besides the registers above. Only the registers above are read by default;
  administrators switch on more in the panel's **Register** tab (search,
  toggle, save). Switched-on parameters become number or select entities
  (configuration) with the setting range, factory setting and manual page as
  attributes; switching one off removes its entity. Numbers whose range
  starts with OFF accept their OFF value (attribute `off_value`, shown as
  "AUS" in the panel).

Writes only happen when you change a setting (select, number, thermostat, water
heater or the panel) or start a calibration. Each write is range
checked before it is sent and read back afterwards; if the controller keeps a
different value, Home Assistant reports an error.

## Requirements

- Home Assistant 2026.9 or later.
- The controller's Modbus TCP interface reachable from Home Assistant
  (default port 502). The unit ID of the tested controller is 254.

## Installation

1. HACS → three dots → **Custom repositories** → add
   `https://github.com/Taumi007/ha-ecl-modbus` as type **Integration**.
2. Install **Danfoss ECL Comfort (Modbus)** and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Danfoss ECL Comfort
   (Modbus)**.

Poll intervals (default 15 s, slow values 60 s) are in the integration's
options.

## Moving from a `modbus:` YAML hub

A YAML hub keeps its own connection, separate from the shared one. You can run
both side by side to compare values; then remove the YAML entities and give the
new entities the old entity IDs if automations, helpers or dashboards use them.

## Registers

Addresses in `custom_components/ecl_modbus/core/applications/` are protocol
addresses; Danfoss documents parameter numbers (PNU), which are one higher.
Each entity shows both as attributes (`modbus_address`, `pnu`).

The parameter list in `core/applications/p330_catalog.py` is generated from
the appendix of the Danfoss manual *ECL Comfort 310, Applikation P330*
(AQ120086463710de-000601, pages 159-170). The manual does not say how
they are encoded on Modbus; checked against the display of an ECL Comfort 310
with P330.15: lists ("OFF; ON", "AUSSEN; RAUM") hold the entry's index from
0, a range "OFF, a bis b" holds a - 1 for OFF, a range with one decimal holds
tenths. Every write is range checked and read back.

## Development

```bash
uv venv -p 3.14
uv pip install -r requirements_test.txt ruff
ruff check . && ruff format --check . && pytest
```

Not affiliated with Danfoss.
