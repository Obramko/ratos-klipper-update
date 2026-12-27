"""RatOS bug 3: a third motor on the X or dual_carriage rail.

The hybrid CoreXY kinematics support one or two motors on these rails. The
config error for a third one was itself broken: it raised an AttributeError,
which Klipper reports as "Error loading kinematics 'ratos_hybrid_corexy'".
Run from tests/: python -m unittest ratos_bugs.test_bug3
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stack

STACK = "bug3"
CONFIG = "v-core-4-idex-owner"
# Free pins of the Octopus: step and dir of two more motors
PINS = (("PE12", "PE13"), ("PE14", "PE15"))
MOVES = [{"name": g, "gcode": g} for g in (
    "G28", "G1 X100 Y100 F6000", "G1 X400 Y300", "T1", "G1 X200 Y150 F6000",
    "SET_DUAL_CARRIAGE CARRIAGE=1", "G1 X450 Y200",
    "SET_DUAL_CARRIAGE CARRIAGE=0", "G1 X50", "IDEX_COPY", "G1 X260 Y60",
    "IDEX_MIRROR", "G1 X230 Y90", "G28 X")]
# RatOS stops the printer after startup unless "inverted" is set
NO_INVERTED_CHECK = "[gcode_macro VERIFY_HYBRID_INVERTED]\ngcode:\n\tG4 P0\n"


def config(inverted, rail=None, extra_motors=0):
    text = "[ratos_hybrid_corexy]\ninverted: %s\n" % inverted
    for index, (step, direction) in enumerate(PINS[:extra_motors], 1):
        text += ("[%s%d]\nstep_pin: %s\ndir_pin: %s\nmicrosteps: 16\n"
                 "rotation_distance: 40\n" % (rail, index, step, direction))
    return text if inverted else text + NO_INVERTED_CHECK


def travel(snapshots, motor):
    return sum(s["steppers"][motor]["travel"] for s in snapshots)


class ThirdMotorTest(unittest.TestCase):
    def check_refused(self, rail, inverted):
        with self.assertRaises(stack.KlippyFailed) as caught:
            stack.run_scenario(STACK, CONFIG, [],
                               config(inverted, rail, extra_motors=2))
        log = str(caught.exception)
        self.assertNotIn("AttributeError", log)
        self.assertNotIn("Error loading kinematics", log)
        self.assertIn("Config error\nTraceback", log)
        self.assertIn("Error: Unexpected stepper configuration\n", log)

    def test_x_not_inverted(self):
        self.check_refused("stepper_x", False)

    def test_x_inverted(self):
        self.check_refused("stepper_x", True)

    def test_dual_carriage_not_inverted(self):
        self.check_refused("dual_carriage", False)

    def test_dual_carriage_inverted(self):
        self.check_refused("dual_carriage", True)


class SupportedMotorsTest(unittest.TestCase):
    maxDiff = 3000

    def check_same_moves(self, extra_config):
        """The unpatched RatOS in build/old is the reference."""
        old = stack.run_scenario("old", CONFIG, MOVES, extra_config)
        new = stack.run_scenario(STACK, CONFIG, MOVES, extra_config)
        self.assertEqual(old, new)
        self.assertEqual([s["error"] for s in new], [None] * len(new))
        for motor in ("stepper_x", "dual_carriage", "stepper_y"):
            self.assertGreater(travel(new, motor), 0)
        return new

    def test_stock_idex_moves_as_before(self):
        self.check_same_moves("")

    def test_two_motors_per_rail_move_as_before(self):
        for inverted in (False, True):
            for rail in ("stepper_x", "dual_carriage"):
                with self.subTest(rail=rail, inverted=inverted):
                    new = self.check_same_moves(config(inverted, rail, 1))
                    self.assertGreater(travel(new, rail + "1"), 0)


if __name__ == "__main__":
    unittest.main()
