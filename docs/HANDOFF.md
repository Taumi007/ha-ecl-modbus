# Handover

## State (0.7.0)

- 0.7.0: panel rebuilt in the look of ha-vaillant-ebusd (`style.js` and
  `util.js` started as copies). Overview tiles, tabs per part of the plant,
  prepared changes with a confirmation bar in the card, one sheet
  (`panel.openSheet`) for all editors including the mixer's. The modules are
  served at `/ecl_modbus_static/<version>/`, so raise the version whenever a
  frontend file changes. `tests/ui/` has a mock page and `shot.js`.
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
- Package 3 done in 0.4.0.
- Package 4 (0.6.0), automatic calibration: `core/calibration.py` (step
  metrics, `tune` rules, pure) and `calibration.py` (`Calibration` run as an
  entry background task, `CalibrationStore` in `.storage` with the original
  min. flow temperature/Xp/Tn of a running calibration and the last result
  per circuit, `async_restore_interrupted` at setup). Steps are made with
  the circuit's "Min. Temperatur" (11177 / 15177): the flow target becomes
  max(heat curve, limit). Websocket `mixer_calibrate`, `mixer_calibrate_abort`,
  `mixer_restore`; state is pushed as `calibration` events on the
  `mixer_subscribe` stream and returned by `mixer_parameters`. Run on the
  owner's controller for both circuits (circuit 1 suggest only, master
  converged); tuning factors are first guesses (oscillating
  Xp x1.5, overshoot > 25 % Xp x1.3 Tn x1.2, > 10 % Xp x1.15, slow Xp x0.8,
  offset Xp x0.9 Tn x0.7). The passive measurement now says "no
  excitation" when the flow stays in the neutral zone without pulses.
- Write hold (0.7.0-beta.2): `core/write_hold.py` decides in
  `coordinator.async_write` whether a write passes, waits or is refused while
  a calibration runs (`coordinator.hold`); the calibration's own writes use
  `bypass_hold`. Waiting changes are in `.storage` with the original values
  and written after the restore, also after a restart (dropped after 1 h or
  when frost protection/manual mode is on). `MixerSampler.note_write` sends
  `mark` events for writes during a measurement.
- 0.7.0-beta.3: `async_unload_entry` stops a running calibration and waits up
  to 20 s for its restore; if that fails, the original values stay stored for
  the next setup, and `async_remove_entry` names them in a notification before
  it deletes the stored files. Unique IDs still start with the entry's unique
  ID (host:port:unit): `_async_follow_address` renames them at setup after the
  address changed. Degree days are saved with `async_save` every 5 minutes
  (`async_delay_save` was put off by every poll).
- Parameter catalog: `core/applications/p330_catalog.py`, 106 subtype-15
  parameters from the manual's appendix (pages 159-170), keys `param_<ID>`,
  slow cycle, off by default. Since 0.4.0 numbers or selects (writable):
  encoding checked by the owner on the display (Motorschutz raw 9 = AUS,
  Gebäudefaktor 9 = AUS, Optimierter Stopp 0 = AUS, Optimiergröße 0 =
  AUSSEN). Setup removes registry entries whose platform changed.
- Register map: `core/applications/p330_15.py`, taken from the owner's working
  `modbus:` YAML hub (`packages/configuration_pack_ecl310.yaml` on their Home
  Assistant). Checked on 2027-01-01 against Danfoss "Kommunikationsbeschreibung
  Regler ECL 296/310 Modbus TCP" (AX582049395140de-000101), which lists the
  PNUs for all applications: every curated PNU means what we use it for (the
  outputs 4001-4003, 4007 and 4010 lie in ranges it only abbreviates). It gives
  no scaling for the heat meter (6006-6015), and calls all scalings a guideline
  (Xp 11184: 10 there, whole K in the P330 manual and on the controller).

## Known gaps / open questions

- First parameter snapshot on the owner's controller: 17.12.2026, 110 of 110
  read. Control parameters there: circuit 1 Xp 18 K, Tn 240 s, M run time
  120 s, Nz 1 K, min. pulse 20; master Xp 45 K, Tn 489 s, M run time 70 s,
  Nz 1 K. Master limit Y1/Y2 (15116/15117) 25.0 with unit "Wh, kW".
- Binary sensors read bit 0 of the register, like the YAML hub did. On the
  owner's controller PNU 11052 (circuit 1 hot water priority) holds a non-zero
  value with bit 0 clear. Danfoss lists it as "TWW Prior.", a setting (P330
  manual p. 98: 11052 "AUS/EIN/AUS", 15052 "OFF; ON"), not a live state: from
  2026-12-25 to 2027-01-01 it stayed off through nine hot water charges. Since
  0.7.0-beta.3 reason text, panel and calibration use the hot water pump
  (4010) instead, and both priority entities are off by default.

- The YAML had three "Raum … A S13" registers (10212-10214) that all read 192.
  Danfoss: 10212 raw sensor 12, 10213 raw sensor 13 of room unit ECA 30 A,
  10214 reserved for it. Left out; 192 presumably means nothing is connected.
- Setpoint ranges for numbers are conservative (room 10-30 °C, hot water
  45-65 °C, heat curve 0.1-4.0); widen only from the Danfoss document.
- Whether the controller accepts two TCP connections at once matters while the
  YAML hub runs in parallel; watch for timeouts.
- The write hold has not been tried in a calibration on the owner's controller.

## Release

Raise `version` in `manifest.json`, add a section to `CHANGELOG.md` (German)
and push to `main`: `.github/workflows/release.yml` runs the checks and creates
tag and release. Versions with `-beta.N` become pre-releases, which Home
Assistant offers only with beta versions switched on for the repository. A push
without a new version creates no release.
