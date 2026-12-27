"""RatOS bug 5: VAOC's Z offset message does not say which toolhead it is for.

_VAOC_Z_OFFSET_PROBE_SAVE_PROBE_RESULT printed "T offset set: Z ...", because
it used a variable that is only defined in other macros.
Run from tests/: python -m unittest ratos_bugs.test_bug5
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stack

STACK = "bug5"
CONFIG = "v-core-4-idex-owner"
# Heights where the left and the right nozzle press VAOC's switch
SWITCH = (1.52, 1.555)
CALIBRATE = "_VAOC_CALIBRATE_Z_OFFSET"
STEPS = [{"name": "switch", "call": "switch %g %g" % SWITCH}] + [
    {"name": g, "gcode": g, "status": ["save_variables"]}
    for g in ("G28", "Z_TILT_ADJUST", "_VAOC_START", CALIBRATE)]


# _VAOC_START of a fixed camera moves the left toolhead to the camera while the
# right one is there, if the right one is the default ("Move out of range").
# That is another problem; a loose camera takes the way without it.
CAMERA = {0: "", 1: "[gcode_macro _VAOC]\nvariable_is_fixed: False\n"}


def calibrate(default_toolhead):
    return stack.run_scenario(
        STACK, CONFIG, STEPS,
        "[gcode_macro RatOS]\nvariable_default_toolhead: %d\n%s"
        % (default_toolhead, CAMERA[default_toolhead]))


class OffsetMessageTest(unittest.TestCase):
    def check(self, default_toolhead):
        other = 1 - default_toolhead
        snapshots = calibrate(default_toolhead)
        self.assertEqual([s["error"] for s in snapshots if s["error"]], [])
        result = next(s for s in snapshots if s["name"] == CALIBRATE)
        text = "\n".join(result["responses"])
        saved = result["status"]["save_variables"]["variables"]
        # The offset itself has always been right
        offset = SWITCH[default_toolhead] - SWITCH[other]
        self.assertAlmostEqual(saved["idex_zoffset"], offset, delta=.003)
        self.assertAlmostEqual(saved["idex_zoffsetcontrolpoint"],
                               SWITCH[default_toolhead], delta=.003)
        # The summary at the end names the toolhead correctly
        self.assertEqual(
            re.findall(r"VAOC: T(\S*) toolhead z-offset (\S+)", text),
            [(str(other), "%.6f" % saved["idex_zoffset"])])
        self.assertEqual(
            re.findall(r"VAOC: T(\S*) offset set: Z (\S+)", text),
            [(str(other), "%.6f" % saved["idex_zoffset"])])

    def test_left_toolhead_is_the_default(self):
        self.check(0)

    def test_right_toolhead_is_the_default(self):
        self.check(1)


if __name__ == "__main__":
    unittest.main()
