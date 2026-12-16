"""Register map for ECL Comfort 310, application key P330.15.

Every address here comes from a working ``modbus:`` YAML configuration of an
ECL Comfort 310 running P330.15; the comments give the Danfoss parameter number
(PNU = address + 1). Registers are added here once they are checked against the
Danfoss Modbus documentation for the application.
"""

from __future__ import annotations

from ..registers import Application, DataType, Group, Kind, Register

CELSIUS = "°C"

# Raw value of the operating mode registers (PNU 4201 and 4202).
MODE_OPTIONS = (
    "manual",
    "scheduled",
    "comfort",
    "setback",
    "frost_protection",
)


def _temperature(
    key: str,
    address: int,
    group: Group,
    *,
    scale: float = 0.01,
    slow: bool = False,
) -> Register:
    return Register(
        key=key,
        address=address,
        kind=Kind.SENSOR,
        group=group,
        data_type=DataType.INT16,
        scale=scale,
        precision=1,
        unit=CELSIUS,
        device_class="temperature",
        state_class="measurement",
        slow=slow,
    )


def _relay(key: str, address: int, group: Group, icon: str) -> Register:
    return Register(
        key=key,
        address=address,
        kind=Kind.BINARY_SENSOR,
        group=group,
        data_type=DataType.UINT16,
        icon=icon,
    )


P330_15 = Application(
    key="p330_15",
    name="P330.15",
    probe_address=10200,
    registers=(
        # General
        _temperature("outdoor_temperature", 10200, Group.GENERAL, slow=True),  # S1
        # Supply (district heating, heat meter)
        _temperature("supply_flow_temperature", 6005, Group.SUPPLY),  # 6006
        _temperature("supply_return_temperature", 10204, Group.SUPPLY),  # S5
        _temperature("supply_return_limit", 15254, Group.SUPPLY),  # 15255
        Register(
            key="supply_flow_rate",  # 6008
            address=6007,
            kind=Kind.SENSOR,
            group=Group.SUPPLY,
            data_type=DataType.UINT32,
            scale=0.1,
            precision=1,
            unit="L/h",
            device_class="volume_flow_rate",
            state_class="measurement",
        ),
        Register(
            key="supply_power",  # 6010
            address=6009,
            kind=Kind.SENSOR,
            group=Group.SUPPLY,
            data_type=DataType.UINT32,
            scale=0.1,
            precision=1,
            unit="kW",
            device_class="power",
            state_class="measurement",
        ),
        Register(
            key="supply_energy",  # 6014
            address=6013,
            kind=Kind.SENSOR,
            group=Group.SUPPLY,
            data_type=DataType.UINT32,
            scale=0.1,
            precision=1,
            unit="kWh",
            device_class="energy",
            state_class="total_increasing",
            slow=True,
        ),
        # Master
        _temperature("master_flow_temperature", 10202, Group.MASTER),  # S3
        _temperature("master_flow_target", 15252, Group.MASTER),  # 15253
        _relay("master_valve_opening", 3999, Group.MASTER, "mdi:valve-open"),  # 4000
        _relay("master_valve_closing", 4000, Group.MASTER, "mdi:valve-closed"),  # 4001
        _relay("master_dhw_priority", 15051, Group.MASTER, "mdi:water-boiler"),  # 15052
        # Heating circuit 1
        _temperature("circuit_1_flow_temperature", 10203, Group.CIRCUIT_1),  # S4
        _temperature("circuit_1_flow_target", 11253, Group.CIRCUIT_1),  # 11254
        _temperature("circuit_1_return_temperature", 10205, Group.CIRCUIT_1),  # S6
        _temperature("circuit_1_return_limit", 11255, Group.CIRCUIT_1),  # 11256
        _relay("circuit_1_pump", 4006, Group.CIRCUIT_1, "mdi:pump"),  # 4007
        _relay(
            "circuit_1_valve_opening", 4001, Group.CIRCUIT_1, "mdi:valve-open"
        ),  # 4002
        _relay(
            "circuit_1_valve_closing", 4002, Group.CIRCUIT_1, "mdi:valve-closed"
        ),  # 4003
        _relay(
            "circuit_1_dhw_priority", 11051, Group.CIRCUIT_1, "mdi:water-boiler"
        ),  # 11052
        Register(
            key="circuit_1_mode",  # 4201
            address=4200,
            kind=Kind.SELECT,
            group=Group.CIRCUIT_1,
            data_type=DataType.UINT16,
            options=MODE_OPTIONS,
            icon="mdi:radiator",
        ),
        Register(
            key="circuit_1_comfort_setpoint",  # 11180
            address=11179,
            kind=Kind.NUMBER,
            group=Group.CIRCUIT_1,
            scale=0.1,
            precision=1,
            unit=CELSIUS,
            device_class="temperature",
            minimum=10,
            maximum=30,
            step=0.5,
        ),
        Register(
            key="circuit_1_setback_setpoint",  # 11181
            address=11180,
            kind=Kind.NUMBER,
            group=Group.CIRCUIT_1,
            scale=0.1,
            precision=1,
            unit=CELSIUS,
            device_class="temperature",
            minimum=10,
            maximum=30,
            step=0.5,
        ),
        Register(
            key="circuit_1_heat_curve",  # 11175
            address=11174,
            kind=Kind.NUMBER,
            group=Group.CIRCUIT_1,
            scale=0.1,
            precision=1,
            icon="mdi:chart-bell-curve-cumulative",
            minimum=0.1,
            maximum=4.0,
            step=0.1,
        ),
        # Domestic hot water
        _temperature("dhw_temperature", 10209, Group.DHW, slow=True),  # 10210
        _relay("dhw_pump", 4009, Group.DHW, "mdi:pump"),  # 4010
        Register(
            key="dhw_mode",  # 4202
            address=4201,
            kind=Kind.SELECT,
            group=Group.DHW,
            data_type=DataType.UINT16,
            options=MODE_OPTIONS,
            icon="mdi:water-boiler",
        ),
        Register(
            key="dhw_setpoint",  # 12190
            address=12189,
            kind=Kind.NUMBER,
            group=Group.DHW,
            scale=0.1,
            precision=1,
            unit=CELSIUS,
            device_class="temperature",
            minimum=45,
            maximum=65,
            step=0.5,
        ),
    ),
)
