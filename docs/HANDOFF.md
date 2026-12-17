# Handover

## State (0.5.0)

- Integration for ECL Comfort 310, application P330.15, over the shared Modbus
  connection. Config flow (user, reconfigure), options flow (poll intervals),
  sensors, binary sensors, selects (operating modes), numbers (setpoints, heat
  curve), sidebar panel, websocket commands `ecl_modbus/get`,
  `ecl_modbus/registers` and `ecl_modbus/set_registers` (admin only).
- Register selection: entry option `registers` (list of keys; missing means
  the registers with `polled_by_default`). The coordinator reads and the
  platforms create entities only for the selection; setup removes registry
  entries of registers no longer selected. The options flow keeps the option.
- Package 1 of the owner's plan (0.3.0): `climate.py` (circuit 1),
  `water_heater.py` (hot water), derived values (`core/derived.py`, with
  `circuit_reason` giving a code + params so the panel translates it),
  degree days (`core/degree_days.py`, stored in `.storage`), parameter
  snapshots (`core/backup.py`, `parameters.py`, `button.py`, websocket
  `snapshot*`, panel tab "Sicherung"). `entity.entity_keys` is the one list
  of entities an entry has; setup removes registry entries not in it.
- Package 2 (0.5.0), mixer workshop: `core/mixer.py` (circuits, analysis,
  advice codes with suggested values, calculators; pure), `mixer.py`
  (`MixerSampler`: one 1 s reader per circuit shared by all subscribers,
  stops with the last one, after an hour, after 10 failed reads or on
  unload), websocket `mixer_subscribe` (subscription: init, sample,
  parameters, stopped, error events), `mixer_parameters` and `mixer_write`
  (takes a parameter snapshot, then writes and reads back). Panel tab
  "Mischer" in `frontend/ecl-modbus-mixer.js`, loaded on demand; its texts
  live in that module. The relays are sampled once a second, so pulses
  shorter than that can be missed (min. pulse is value x 20 ms, manual p. 95).
- Package 3 done in 0.4.0. Next: package 4, guided Ziegler-Nichols (manual
  p. 96) and automatic step-response calibration, shadow mode first,
  restore on abort. The workshop's "critical" advice (Tn = 999 and a steady
  oscillation) is the measuring half of it.
- Parameter catalog: `core/applications/p330_catalog.py`, 106 subtype-15
  parameters from the manual's appendix (pages 159-170), keys `param_<ID>`,
  slow cycle, off by default. Since 0.4.0 numbers or selects (writable):
  encoding checked by the owner on the display (Motorschutz raw 9 = AUS,
  Gebäudefaktor 9 = AUS, Optimierter Stopp 0 = AUS, Optimiergröße 0 =
  AUSSEN). Setup removes registry entries whose platform changed.
- Register map: `core/applications/p330_15.py`, taken from the owner's working
  `modbus:` YAML hub (`packages/configuration_pack_ecl310.yaml` on their Home
  Assistant). Not yet checked against the Danfoss Modbus document for P330
  (AQ120086463710de-000601.pdf on assets.danfoss.com).

## Known gaps / open questions

- First parameter snapshot on the owner's controller: 17.12.2026, 110 of 110
  read. Control parameters there: circuit 1 Xp 18 K, Tn 240 s, M run time
  120 s, Nz 1 K, min. pulse 20; master Xp 45 K, Tn 489 s, M run time 70 s,
  Nz 1 K. Master limit Y1/Y2 (15116/15117) 25.0 with unit "Wh, kW".
- Binary sensors read bit 0 of the register, like the YAML hub did. On the
  owner's controller PNU 11052 (circuit 1 hot water priority) holds a non-zero
  value with bit 0 clear; what the other bits mean is still to be checked.

- The YAML had three "Raum … A S13" registers (10212-10214) that all read 192;
  left out until the document says what they are.
- Setpoint ranges for numbers are conservative (room 10-30 °C, hot water
  45-65 °C, heat curve 0.1-4.0); widen only from the Danfoss document.
- Whether the controller accepts two TCP connections at once matters while the
  YAML hub runs in parallel; watch for timeouts.
- No climate entities; modes and setpoints are separate select/number entities.

## Release

Bump `version` in `manifest.json`, tag `vX.Y.Z`, create a GitHub release; HACS
picks up releases (or the default branch if there are none).
