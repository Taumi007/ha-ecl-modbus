"""Constants for the ECL Modbus integration."""

from __future__ import annotations

from datetime import timedelta
import logging

DOMAIN = "ecl_modbus"
LOGGER = logging.getLogger(__package__)

CONF_UNIT_ID = "unit_id"
CONF_APPLICATION = "application"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_SLOW_INTERVAL = "slow_interval"
CONF_REGISTERS = "registers"
CONF_ROOM_SENSOR = "room_sensor"

DEFAULT_PORT = 502
DEFAULT_UNIT_ID = 254
DEFAULT_NAME = "ECL310"
DEFAULT_APPLICATION = "p330_15"
DEFAULT_SCAN_INTERVAL = 15
DEFAULT_SLOW_INTERVAL = 60

READ_TIMEOUT = 3.0
"""Seconds to wait for an answer; the YAML hub used 1 s with delays."""

MANUFACTURER = "Danfoss"
MODEL = "ECL Comfort 310"

PANEL_URL_PATH = "ecl-modbus"
PANEL_STATIC_URL = "/ecl_modbus_static"
PANEL_COMPONENT = "ecl-modbus-panel"

MIN_UPDATE_INTERVAL = timedelta(seconds=5)
