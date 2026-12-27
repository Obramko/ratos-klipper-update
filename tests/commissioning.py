"""Rat Rig's commissioning guide for the V-Core 4 IDEX as g-code.

https://wiki.ratrig.com/products/v-core-4-1/commissioning-guide/idex
(RatOS 2.1 owners of a V-Core 4.0 are sent to the 4.1 guide as well.)

Every session ends where the guide restarts Klipper. The next one starts from
the files the previous one has written. Buttons are replaced by the commands
Mainsail and the RatOS configurator send for them.
"""
import re


def _jog(axis, *distances):
    """Mainsail's move buttons."""
    feed = 1500 if axis == "Z" else 6000
    return ["SAVE_GCODE_STATE NAME=_ui_movement\nG91\nG1 %s%s F%d\n"
            "RESTORE_GCODE_STATE NAME=_ui_movement" % (axis, d, feed)
            for d in distances]


def _start_print(size, tools="0", temps="220,220", first="60"):
    return ("START_PRINT EXTRUDER_TEMP=%s EXTRUDER_OTHER_LAYER_TEMP=%s"
            " BED_TEMP=%s TOTAL_LAYER_COUNT=2 INITIAL_TOOL=%s"
            " TOTAL_TOOLSHIFTS=%d USED_TOOLS=%s"
            " X0=%d Y0=%d X1=%d Y1=%d" % (
                temps, temps, first, tools[0], 4 * (len(tools) > 1), tools,
                size / 2 - 60, size / 2 - 15, size / 2 + 60, size / 2 + 15))


def _macro(**values):
    """A [gcode_macro RatOS] block, as the guide has it for printer.cfg."""
    return "\n[gcode_macro RatOS]\n" + "".join(
        "variable_%s: %s\n" % item for item in values.items())


# The web page saves the position before it changes the tool or closes
_VAOC_T1 = ["_VAOC_SET_TOOL", "_VAOC_LOAD_TOOL T=1"]
_VAOC_T0 = ["_VAOC_SET_TOOL", "_VAOC_LOAD_TOOL T=0"]
_VAOC_STOP = ["_VAOC_SET_TOOL", "_VAOC_END"]
_MESH = ["G28", "Z_TILT_ADJUST", "G28", "BED_MESH_CALIBRATE PROFILE=default"]


def sessions(size):
    """[(name, addition to printer.cfg, [g-code or (call,)])]"""
    middle = size / 2
    square = ["G1 X%g Y%g Z.2 F12000" % (middle - 50, middle - 10),
              "G1 X%g E3 F3000" % (middle + 50), "G1 Y%g E3.5" % (middle + 10),
              "G1 X%g E6.5" % (middle - 50)]
    copy_area = " X0=%d Y0=%d X1=%d Y1=%d" % (
        size / 4 - 30, middle - 15, size / 4 + 30, middle + 15)
    copy_square = ["G1 X%g Y%g Z.2 F12000" % (size / 4 - 25, middle - 10),
                   "G1 X%g E3 F3000" % (size / 4 + 25),
                   "G1 Y%g E3.5" % (middle + 10)]

    def copy_print():
        start = _start_print(size, "0,1")
        return [start[:start.index(" X0=")] + copy_area]
    return [
        # 02 Sanity check
        ("x direction", "", [
            "M18", "SET_CENTER_KINEMATIC_POSITION"]
            + _jog("X", -10, 10, 10, -10)
            + ["SET_DUAL_CARRIAGE CARRIAGE=1"] + _jog("X", -10, 10)
            + ["T1"] + _jog("X", -10, 10, 10, -10)),
        ("y and z direction, end stops", "", [
            "M18", "SET_CENTER_KINEMATIC_POSITION"] + _jog("Y", 1, 1, 1, -1)
            + ["M18"] + ["STEPPER_BUZZ STEPPER=stepper_z" + n
                         for n in ("", "1", "2")]
            + ["SET_CENTER_KINEMATIC_POSITION"] + _jog("Z", 10, -10)
            + ["M18", "QUERY_ENDSTOPS", "Z_OFFSET_QUERY_PROBE"]),
        ("fan, PID T0", "", [
            "M18", "M106 S102", "M106 S0",
            "PID_CALIBRATE_HOTEND TOOLHEAD=0 TEMP=240", "SAVE_CONFIG"]),
        ("PID T1", "", [
            "T1", "M106 S102", "M106 S0",
            "PID_CALIBRATE_HOTEND TOOLHEAD=1 TEMP=240", "SAVE_CONFIG"]),
        ("hot tightening, first Beacon calibration", "", [
            "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=280",
            "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=0",
            "BEACON_INITIAL_CALIBRATION", "SAVE_CONFIG"]),
        ("bed level, mesh, bed PID", "", [
            "M18"] + _MESH + ["Z_TILT_ADJUST", "BED_MESH_CALIBRATE"
                              " PROFILE=default",
                              "PID_CALIBRATE_BED TEMP=60", "SAVE_CONFIG"]),
        # 03 Calibration
        ("belts", "", [
            "G28", "G1 Y272 F6000", "IDEX_COPY", "M18",
            "MEASURE_COREXY_BELT_TENSION"]),
        ("input shaper", "", [
            "GENERATE_SHAPER_GRAPHS", "IDEX_COPY", "GENERATE_SHAPER_GRAPHS",
            "IDEX_MIRROR", "GENERATE_SHAPER_GRAPHS"]),
        ("resonance analysis, Beacon", _macro(
            shaper_x_freq="[48.2, 52.6, 50.4, 50.4]",
            shaper_y_freq="[47.8, 52.2, 50.0, 50.0]",
            shaper_x_type='["mzv", "mzv", "mzv", "mzv"]',
            shaper_y_type='["mzv", "mzv", "mzv", "mzv"]'), [
            ("expansion .06",), "MAYBE_HOME",
            "OSCILLATE FREQ=50 TIME=0.4 AXIS=x",
            "OSCILLATE FREQ=50 TIME=0.4 AXIS=y",
            "OSCILLATE FREQ=50 TIME=0.4 AXIS=1,-1",
            "OSCILLATE FREQ=50 TIME=0.4 AXIS=1,1",
            "BEACON_POKE_TEST", "BEACON_CALIBRATE_NOZZLE_TEMP_OFFSET"]),
        ("compensation mesh", _macro(
            beacon_scan_compensation_enable="True",
            beacon_scan_compensation_profile='"auto"',
            # Watches live samples for minutes, which do not exist offline
            beacon_adaptive_heat_soak="False"), [
            "BEACON_CREATE_SCAN_COMPENSATION_MESH BED_TEMP=60",
            "SAVE_CONFIG"]),
        ("first layer", "", [
            _start_print(size)] + square + [
            "SET_GCODE_OFFSET Z_ADJUST=-0.025 MOVE=1",
            "SET_GCODE_OFFSET Z_ADJUST=0.01 MOVE=1",
            "G1 Y%g E.5" % (middle - 5), "Z_OFFSET_APPLY_PROBE", "END_PRINT",
            "SAVE_CONFIG"]),
        ("VAOC reset", "", ["G28", "Z_TILT_ADJUST", "_VAOC_RESET"]),
        ("VAOC", "", [
            "M84", "_VAOC_START", "_VAOC_SWITCH_LED STATE=1",
            "_VAOC_MOVE Z=.5", "_VAOC_MOVE X=.31 Y=-.22"]
            + _VAOC_T1 + ["_VAOC_MOVE X=-.42 Y=.17"] + _VAOC_T0
            + ["_VAOC_MOVE X=.02 Y=.01"] + _VAOC_T1 + _VAOC_T0 + _VAOC_STOP
            + ["CONFIGURE_DC_ENDSTOP"]),
        ("VAOC cannot reach the camera", "", ["G28", "INCREASE_Y_MAX"]),
        ("Z offset", "", [
            ("switch 1.52 1.555",), "G28", "Z_TILT_ADJUST", "_VAOC_START",
            "_VAOC_MOVE X=.05 Y=.03"] + _VAOC_T1 + ["_VAOC_MOVE X=.01 Y=-.02"]
            + _VAOC_T0 + ["_VAOC_CALIBRATE_Z_OFFSET"] + _VAOC_STOP
            + ["CONFIGURE_DC_ENDSTOP"]),
        ("skew", "", [
            "SET_SKEW CLEAR=1", "SET_SKEW XY=141.15,140.9,99.65",
            'SKEW_PROFILE SAVE="my_skew"', "SAVE_CONFIG"]),
        # 04 Operation: two colours, copy, mirror, swapped toolheads
        ("prints", _macro(skew_profile='"my_skew"'), [
            _start_print(size, "0,1")] + square + ["T1"] + square + [
            "_ON_LAYER_CHANGE LAYER=2", "G1 Z.4 F600", "T0",
            "G1 X%g Y%g E1 F3000" % (middle, middle), "END_PRINT",
            "IDEX_COPY"] + copy_print() + copy_square + ["END_PRINT",
            "IDEX_MIRROR"] + copy_print() + copy_square + ["END_PRINT",
            "IDEX_SINGLE", "REMAP_TOOLHEADS TOOLHEADS=1,0",
            _start_print(size, "0,1")] + square + ["T1"] + square + [
            "END_PRINT", "REMAP_TOOLHEADS TOOLHEADS="]),
    ]


def steps(commands):
    # Commands with only one word more than once need no different names: the
    # comparison goes by position
    return [{"name": c[0], "call": c[0]} if isinstance(c, tuple)
            else {"name": re.sub(r"\s*\n\s*", " | ", c), "gcode": c}
            for c in commands]
