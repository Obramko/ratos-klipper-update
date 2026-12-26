"""Write a protocol dictionary for the Beacon probe.

Beacon's firmware is closed, so there is nothing to compile. The commands are
the ones beacon.py looks up, the constants are the ones a real Beacon RevH
reports in klippy.log, and the generic Klipper commands come from a compiled
dictionary.

Usage: make_beacon_dict.py <base dictionary> <output>
"""
import json
import sys

COMMANDS = [
    "beacon_stream en=%u",
    "beacon_set_threshold trigger=%u untrigger=%u",
    "beacon_home trsync_oid=%c trigger_reason=%c trigger_invert=%c",
    "beacon_stop_home",
    "beacon_nvm_read len=%c offset=%hu",
    "beacon_contact_home trsync_oid=%c trigger_reason=%c trigger_type=%c",
    "beacon_contact_query",
    "beacon_contact_stop_home",
    "beacon_contact_set_latency_min latency_min=%c",
    "beacon_contact_set_sensitivity sensitivity=%c",
    "beacon_accel_stream en=%c scale=%c",
]
RESPONSES = [
    "beacon_nvm_data bytes=%*s offset=%hu",
    "beacon_contact_state triggered=%c detect_clock=%u",
    "beacon_data samples=%c start_clock=%u delta_clock=%u data=%*s",
    "beacon_status mcu_temp=%u supply_voltage=%u coil_temp=%u status=%u",
    "beacon_contact armed_clock=%u trigger_clock=%u detect_clock=%u"
    " latency=%c error=%c",
    "beacon_accel_data start_clock=%u delta_clock=%u data=%*s",
    "beacon_accel_state en=%c err=%c",
]
CONSTANTS = {
    "ADC_MAX": 4095, "BEACON_ACCEL_BITS": 12,
    "BEACON_ACCEL_SCALE_2G": "0.98", "BEACON_ACCEL_SCALE_4G": "1.95",
    "BEACON_ACCEL_SCALE_8G": "3.91", "BEACON_ACCEL_SCALE_16G": "7.81",
    "BEACON_ADC_SMOOTH_COUNT": 16, "BEACON_HAS_ACCEL": 1, "BEACON_REV": "H",
    "CLOCK_FREQ": 32000000, "MCU": "beacon", "STATS_SUMSQ_BASE": 256,
}
GENERIC = ("allocate_oids", "clear_shutdown", "config_trsync", "debug_",
           "emergency_stop", "finalize_config", "get_", "identify", "reset ",
           "reset", "trsync_", "stepper_stop_on_trigger")


def main():
    with open(sys.argv[1]) as f:
        base = json.load(f)
    commands = {k: v for k, v in base["commands"].items()
                if k.startswith(GENERIC)}
    next_id = max(list(base["commands"].values())
                  + list(base["responses"].values())) + 1
    for name in COMMANDS:
        commands[name] = next_id
        next_id += 1
    base["commands"] = commands
    for name in RESPONSES:
        base["responses"][name] = next_id
        next_id += 1
    base["config"] = CONSTANTS
    base["enumerations"] = {
        "static_string_id": base["enumerations"]["static_string_id"],
        "beacon_accel_scales": {"2g": 0, "4g": 1, "8g": 2, "16g": 3},
    }
    base["app"], base["version"] = "Beacon", "Beacon 2.1.0"
    with open(sys.argv[2], "w") as f:
        json.dump(base, f)


if __name__ == "__main__":
    main()
