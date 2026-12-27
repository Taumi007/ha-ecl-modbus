# ECL Modbus – notes for contributors and agents

- Custom Home Assistant integration, domain `ecl_modbus`, installed via HACS.
  Needs Home Assistant 2026.9+ for the shared Modbus connection
  (`homeassistant.components.modbus.async_get_unit` /
  `async_get_temporary_unit`); do not open connections of our own and do not
  use the deprecated `modbus.get_hub`.
- `custom_components/ecl_modbus/core/` is pure Python (no Home Assistant or
  modbus_connection imports): register maps, codec, reader. Keep it that way.
- Register addresses are zero-based protocol addresses; the Danfoss PNU is
  address + 1. Only add registers that are checked against the Danfoss Modbus
  documentation for that application or a working installation, and say which.
  Catalog parameters (`p330_catalog.py`, generated from the manual) are off
  by default and writable only with the encoding checked on the controller
  (lists from 0, OFF = lowest - 1, tenths); only `polled_by_default` registers are read
  until the user selects more in the panel (entry option `registers`).
- Never write to the controller except from an explicit user action
  (select/number/climate/water_heater service call, a confirmed
  `ecl_modbus/mixer_write` from the panel, which backs up first, or a
  calibration the user started and confirmed, which backs up first, stores
  the original values before its first write and always sets back the
  temporary flow limit). The one write without a user action: setup puts
  back the stored original values of a calibration that was cut off (and then
  writes the service calls that waited for its end, `core/write_hold.py`).
  Parameter backups and the mixer measuring mode only read. Setup and polling only read
  (`tests/test_init.py::test_no_write_during_setup_and_polling`). Every write is
  range checked in `core/codec.py` and read back in `core/reader.py`.
- Code, comments and commit messages in English; UI strings in `strings.json`,
  `translations/en.json` and `translations/de.json` (keep all three in sync).
  German entity names follow the user's former YAML names on purpose.
- Sidebar panel: `custom_components/ecl_modbus/frontend/`, entry
  `ecl-modbus-panel.js` (`views.js` tabs for everyone, `admin.js` admin tabs,
  `style.js`, `i18n.js`, `util.js`), look of ha-vaillant-ebusd, no dependency on
  it; a tap only prepares a change, a confirmation writes it. Served below a
  path with the version. Screenshots and click test: `tests/ui/shot.js`.
  Plain ES modules, no build step, HA theme variables only, usable in the HA
  iPhone app (bottom sheet, 44 px touch targets). Structure from the
  `ecl_modbus/get` websocket command, values from entity states; the admin-only
  Register tab uses `ecl_modbus/registers` and `ecl_modbus/set_registers`; the
  Mixer tab is `frontend/ecl-modbus-mixer.js` (loaded on demand, own texts,
  `ecl_modbus/mixer_*`). Check with
  `node --input-type=module --check < file.js`.
- Tests: `uv venv -p 3.14 && uv pip install -r requirements_test.txt ruff`,
  then `ruff check .`, `ruff format --check .` and `pytest`. Uses Home
  Assistant's own `pytest-homeassistant` package (same release as
  `homeassistant`), not pytest-homeassistant-custom-component.
- Handover notes: `docs/HANDOFF.md`.
