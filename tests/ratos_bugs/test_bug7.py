"""RatOS bug 7: loading and unloading filament in copy and mirror mode.

Both extruder motors follow T0 there. RatOS refused to load or unload only
while a print was paused. Otherwise it turned both motors for T0 and none for
T1, and reported success.

Runs RatOS's original stack with the branch fix/filament-in-copy-mode:
    cd tests && ../.venv/bin/python -m unittest ratos_bugs.test_bug7
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stack
from compare import compare, load_accepted

OWNER = "v-core-4-idex-owner"
COMMANDS = ("LOAD_FILAMENT", "UNLOAD_FILAMENT")


def steps(*lines):
    return [{"name": line, "gcode": line} for line in lines]


class FilamentInCopyModeTest(unittest.TestCase):
    maxDiff = 3000
    stack = "bug7"

    def assert_as_before(self, config, scenario):
        old = stack.run_scenario("old", config, scenario)
        new = stack.run_scenario(self.stack, config, scenario)
        self.assertEqual(
            compare(old, new, accepted=load_accepted(), config=config), [])
        self.assertEqual([s["error"] for s in new], [None] * len(new))
        return new

    def assert_refused(self, snap):
        # Klipper puts "Error evaluating 'gcode_macro ...'" before the message
        self.assertRegex(snap["error"] or "", "(Load|Unload)ing filament in "
                         "Copy or Mirror mode is not supported!", snap["name"])
        self.assertEqual({name: s["travel"]
                          for name, s in snap["steppers"].items()},
                         dict.fromkeys(snap["steppers"], 0), snap["name"])

    def test_refused_in_copy_and_mirror_mode(self):
        commands = steps(*(
            "%s TOOLHEAD=%d" % (command, toolhead)
            for command in COMMANDS for toolhead in (0, 1)))
        for mode in ("COPY", "MIRROR"):
            snaps = stack.run_scenario(
                self.stack, OWNER,
                steps("G28", "IDEX_" + mode) + commands
                + steps("IDEX_SINGLE", "LOAD_FILAMENT TOOLHEAD=1"))
            self.assertEqual(snaps[2]["carriage_1"], mode)
            for snap in snaps[3:-2]:
                self.assert_refused(snap)
                self.assertEqual(snap["carriage_1"], mode)
                self.assertEqual(snap["active_extruder"],
                                 snaps[2]["active_extruder"])
            # Single mode still works after the refusals
            self.assertIsNone(snaps[-1]["error"])
            self.assertGreater(snaps[-1]["steppers"]["extruder1"]["travel"], 0)

    def test_sensor_button_is_refused(self):
        # The Orbiter filament sensor's button starts an unload
        snaps = stack.run_scenario(self.stack, OWNER, steps(
            "G28", "IDEX_COPY", "_ON_FILAMENT_SENSOR_BUTTON_PRESSED TOOLHEAD=1"
        ))
        self.assert_refused(snaps[3])

    def test_single_mode_is_as_before(self):
        snaps = self.assert_as_before(OWNER, steps(
            "LOAD_FILAMENT TOOLHEAD=1", "G28", *(
                "%s TOOLHEAD=%d TEMP=230" % (command, toolhead)
                for command in COMMANDS for toolhead in (0, 1)),
            "LOAD_FILAMENT", "UNLOAD_FILAMENT"))
        for snap, moving in zip(snaps[3:-2], ("extruder", "extruder1") * 2):
            for name in ("extruder", "extruder1"):
                travel = snap["steppers"][name]["travel"]
                self.assertEqual(travel > 0, name == moving, snap["name"])

    def test_pause_is_as_before(self):
        # PAUSE leaves copy mode, so filament can be changed after it. This is
        # how a runout and a colour change in a copy print work.
        for mode in ("IDEX_COPY", "IDEX_MIRROR", "T1"):
            snaps = self.assert_as_before(OWNER, steps(
                "G28", mode, "PAUSE RUNOUT=True",
                "UNLOAD_FILAMENT TOOLHEAD=1 AUTOMATED=False",
                "LOAD_FILAMENT TOOLHEAD=1", "UNLOAD_FILAMENT AUTOMATED=True"))
            for snap in snaps[4:6]:
                self.assertGreater(
                    snap["steppers"]["extruder1"]["travel"], 0, snap["name"])

    def test_colour_change_in_copy_mode_is_as_before(self):
        self.assert_as_before(OWNER, steps("G28", "IDEX_COPY", "M600"))

    def test_one_toolhead_is_as_before(self):
        self.assert_as_before("v-core-4-500", steps(
            "G28", *COMMANDS, "PAUSE", *COMMANDS, "M600"))


if __name__ == "__main__":
    unittest.main()
