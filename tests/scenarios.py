"""G-code scenarios for the comparison of the two stacks.

Each function takes a config name and returns the steps, or None when the
scenario makes no sense for that printer. Several steps are meant to fail:
the ported stack must refuse them too, with the same message.
"""
import re


def _size(config):
    match = re.search(r"-(300|400|500)", config)
    return int(match.group(1)) if match else 500


def _steps(*lines):
    return [{"name": line, "gcode": line} for line in lines]


MOTOR_OFF = {"name": "motor off", "call": "motor_off"}


def homing(config):
    """Every axis alone and together, limits of every axis, motors off."""
    size = _size(config)
    return (_steps("G1 X10 F6000", "G1 Z10", "G28 X", "G1 Y10", "G28 X",
                   "G28 Y", "G28 Z", "G28", "G28 X Y", "G90")
            + _steps("G1 X-59 F12000", "G1 X-59.6", "G1 X-60.7", "G1 X10 Y10",
                     "G1 X%d" % size, "G1 X%.2f" % (size + .01),
                     "G1 X%d" % (size + 62), "G1 X100",
                     "G1 Y-14.35", "G1 Y-14.36", "G1 Y%d" % (size + 25),
                     "G1 Y%d" % (size + 50), "G1 Y100",
                     "G1 Z100 F900", "G1 Z%d" % (size + 1), "G1 Z-7.01",
                     "G1 X50 Y60 Z20 F9000")
            + [MOTOR_OFF] + _steps("G1 X20", "G1 Y20", "G1 Z30", "G28 Y",
                                   "G1 X20", "G28", "M84", "G1 X20", "G28"))


def idex_modes(config):
    """SET_DUAL_CARRIAGE in every order, with moves up to both limits."""
    if "idex" not in config:
        return None
    s = _size(config)
    dc = "SET_DUAL_CARRIAGE CARRIAGE=%d MODE=%s"
    return _steps(
        dc % (1, "COPY"), dc % (0, "COPY"), dc % (1, "PRIMARY"),
        dc % (0, "PRIMARY"), "G28", "G90",
        # Both carriages as single tools, with the other one in the way
        "G1 X%d F12000" % (s - 50), dc % (1, "PRIMARY"), "G1 X%d" % (s - 20),
        "G1 X%d" % (s + 10), dc % (0, "PRIMARY"), "G1 X%d" % (s - 40),
        "G1 X50 Y80", dc % (1, "PRIMARY"), "G1 X50", "G1 X104.9",
        "G1 X105.1", "G1 X112", "G1 X120.1", "G1 X%d" % (s - 100),
        "G1 X%d Y30" % (s + 40), "G1 X%d" % (s + 65), "G1 X200 Y60",
        # COPY and MIRROR while carriage 1 is the active one
        dc % (1, "COPY"), "G1 X10", "G1 X-40", "G1 X%d" % (s - 100),
        "G1 X40 Y90", dc % (0, "MIRROR"), dc % (0, "COPY"),
        dc % (1, "MIRROR"), "G1 X10 Y20", "G1 X-50", "G1 X100", "G1 X110",
        "G1 X200", "G1 X0",
        # MIRROR to COPY and back without PRIMARY in between
        dc % (1, "COPY"), "G1 X20", dc % (1, "MIRROR"), "G1 X25",
        dc % (0, "PRIMARY"), "G1 X30 Y30", dc % (1, "COPY"), "G1 X50 Y200",
        dc % (0, "PRIMARY"),
        # State kept by name, and invalid input
        "SAVE_DUAL_CARRIAGE_STATE", dc % (1, "PRIMARY"), "G1 X300",
        "RESTORE_DUAL_CARRIAGE_STATE", "RESTORE_DUAL_CARRIAGE_STATE MOVE=0",
        dc % (1, "WRONG"), dc % (2, "PRIMARY"), "SET_DUAL_CARRIAGE CARRIAGE=1",
        "SET_DUAL_CARRIAGE CARRIAGE=0", "G1 X60 Y60 Z30 F6000",
        "G2 X80 Y80 I20 J0", "G1 X%d Y%d Z50" % (s - 80, s - 80))


def idex_macros(config):
    """RatOS's own tool changes, modes, parking and VAOC."""
    if "idex" not in config:
        return None
    s = _size(config)
    return _steps(
        "T1", "T0", "IDEX_COPY", "IDEX_SINGLE", "G28", "G90", "T1",
        "G1 X%d Y100 F12000" % (s // 2 + 60), "T0", "G1 X100 Y100",
        "T1 X%d Y150" % (s // 2 + 80), "T0 X90 Y120 Z20", "T1", "G28",
        "T1", "G28 X", "G1 X100 Y100", "IDEX_COPY", "G1 X80 Y80",
        "G1 X%d" % (s // 2 + 10), "G28", "G1 X90", "IDEX_MIRROR",
        "G1 X70 Y70", "G1 X20", "G28 Z", "IDEX_SINGLE", "IDEX_PARK",
        "PARK_TOOLHEAD", "T1", "IDEX_MIRROR", "IDEX_SINGLE", "T0",
        "SET_CENTER_KINEMATIC_POSITION", "G28",
        "_VAOC_START", "_VAOC_SET_TOOL T=1", "_VAOC_SET_TOOL T=0",
        "_VAOC_MOVE X=1 Y=1", "_VAOC_END", "G28", "G1 X100 Y100",
        "CALCULATE_DC_ENDSTOP", "M84", "T1", "T0", "G28")


def probing(config):
    """Everything that measures the bed, and moves over the mesh."""
    s = _size(config)
    result = _steps(
        "G28", "G90", "PROBE", "PROBE_ACCURACY",
        "PROBE PROBE_METHOD=contact", "Z_TILT_ADJUST",
        # At the edge of the bed calibration is refused, in the middle it works
        "BEACON_AUTO_CALIBRATE", "G1 X%d Y%d Z5 F6000" % (s // 2, s // 2),
        "BEACON_AUTO_CALIBRATE", "BEACON_AUTO_CALIBRATE SKIP_MODEL_CREATION=1",
        "BEACON_OFFSET_COMPARE", "BED_MESH_CALIBRATE PROFILE=test",
        "G1 X30 Y30 Z2 F6000", "G1 X%d Y%d" % (s - 40, s - 60),
        "G1 X50 Y%d Z.3" % (s - 50), "BED_MESH_PROFILE LOAD=test",
        "SET_GCODE_OFFSET Z=.1 MOVE=1", "G1 X200 Y200", "G28 Z", "G28 X",
        "BED_MESH_CLEAR", "G1 X60 Y60 Z5")
    for step in result:
        if step["name"].startswith("BED_MESH"):
            step["status"] = ["bed_mesh"]
    return result


def printing(config):
    """A whole print: start, moves with tool changes, pause, end."""
    s = _size(config)
    area = "X0=100 Y0=100 X1=%d Y1=%d" % (s - 100, s - 100)
    start = ("START_PRINT EXTRUDER_TEMP=220 BED_TEMP=60 TOTAL_LAYER_COUNT=5"
             " INITIAL_TOOL=0 TOTAL_TOOLSHIFTS=2 USED_TOOLS=0,1 " + area)
    temps = "EXTRUDER_TEMP=220 EXTRUDER_OTHER_LAYER_TEMP=215"
    if "idex" in config:
        temps = temps.replace("220", "220,220").replace("215", "215,215")
    start = start.replace("EXTRUDER_TEMP=220", temps)
    body = _steps("M106 S128", "G92 E0", "G1 X120 Y120 Z.2 F12000",
                  "G1 X180 Y120 E2 F3000", "G1 X180 Y180 E4",
                  "_ON_LAYER_CHANGE LAYER=2", "G1 Z.4 F600")
    if "idex" in config:
        body += _steps("T1", "G1 X150 Y150 F9000", "G1 X170 Y150 E1 F3000",
                       "T0", "G1 X130 Y130 F9000", "G1 X150 Y130 E1 F3000")
    # Stock configs demand a compensation mesh before the first print
    # Adaptive heat soak watches live samples for minutes; off, as on the
    # owner's printer
    return (_steps("SET_GCODE_VARIABLE MACRO=RatOS"
                   " VARIABLE=beacon_adaptive_heat_soak VALUE=False",
                   "BEACON_CREATE_SCAN_COMPENSATION_MESH BED_TEMP=60 PROFILE=c",
                   # The macro ends in SAVE_CONFIG. The restart, which the
                   # bench skips, would drop the active mesh.
                   "BED_MESH_CLEAR", start) + body
            + _steps("PAUSE", "RESUME", "G1 X140 Y140", "END_PRINT", "G28",
                     "CANCEL_PRINT"))


SCENARIOS = {f.__name__: f for f in
             (homing, idex_modes, idex_macros, probing, printing)}
