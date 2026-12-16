# Handover

## State (0.2.0)

- Integration for ECL Comfort 310, application P330.15, over the shared Modbus
  connection. Config flow (user, reconfigure), options flow (poll intervals),
  sensors, binary sensors, selects (operating modes), numbers (setpoints, heat
  curve), sidebar panel, websocket commands `ecl_modbus/get`,
  `ecl_modbus/registers` and `ecl_modbus/set_registers` (admin only).
- Register selection: entry option `registers` (list of keys; missing means
  the registers with `polled_by_default`). The coordinator reads and the
  platforms create entities only for the selection; setup removes registry
  entries of registers no longer selected. The options flow keeps the option.
- Parameter catalog: `core/applications/p330_catalog.py`, 106 subtype-15
  parameters from the manual's appendix (pages 159-170), keys `param_<ID>`,
  read-only diagnostic sensors, slow cycle, off by default.
- Register map: `core/applications/p330_15.py`, taken from the owner's working
  `modbus:` YAML hub (`packages/configuration_pack_ecl310.yaml` on their Home
  Assistant). Not yet checked against the Danfoss Modbus document for P330
  (AQ120086463710de-000601.pdf on assets.danfoss.com).

## Known gaps / open questions

- Catalog values are decoded as signed 16-bit, scaled by 0.1 where the
  manual's range has a decimal. "AUS"/"OFF" and option values are shown raw;
  their Modbus encoding is not documented and still to be checked on the
  controller before any catalog parameter becomes writable.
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
