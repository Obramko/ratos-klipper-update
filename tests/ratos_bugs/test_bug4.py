"""RatOS bug 4: _VAOC_MOVE limits XY moves in the positive direction only.

The 2 mm limit compared the distance without its sign removed: +3 mm was
ignored, -3 mm moved the toolhead over the camera.
Run from tests/: python -m unittest ratos_bugs.test_bug4
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stack

STACK = "bug4"
CONFIG = "v-core-4-idex-owner"
PREPARE = ["G28", "_VAOC_START"]
# (parameters, expected move of the toolhead in X, Y, Z)
WITHIN_LIMIT = [
    ("X=1", (1, 0, 0)), ("X=-1", (-1, 0, 0)),
    ("Y=1", (0, 1, 0)), ("Y=-1", (0, -1, 0)),
    ("X=2", (2, 0, 0)), ("X=-2", (-2, 0, 0)),
    ("Y=2", (0, 2, 0)), ("Y=-2", (0, -2, 0)),
    ("X=2 Y=-2", (2, -2, 0)), ("X=-2 Y=2", (-2, 2, 0)),
]
POSITIVE_OVER_LIMIT = [("X=3", (0, 0, 0)), ("Y=3", (0, 0, 0)),
                       ("X=3 Y=3", (0, 0, 0))]
# One axis over the limit stops the other one as well
NEGATIVE_OVER_LIMIT = [("X=-3", (0, 0, 0)), ("Y=-3", (0, 0, 0)),
                       ("X=-3 Y=-3", (0, 0, 0)), ("X=1 Y=-3", (0, 0, 0)),
                       ("X=-3 Y=1", (0, 0, 0)), ("X=-2.01", (0, 0, 0))]
# The limit is not for Z, and Z goes before X and Y
Z_MOVES = [("Z=.5", (0, 0, .5)), ("Z=-.5", (0, 0, -.5)),
           ("Z=3", (0, 0, 3)), ("Z=-3", (0, 0, -3)),
           ("X=1 Y=1 Z=1", (0, 0, 1)), ("X=-3 Z=-1", (0, 0, -1))]
MOVES = WITHIN_LIMIT + POSITIVE_OVER_LIMIT + NEGATIVE_OVER_LIMIT + Z_MOVES


class VaocMoveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lines = PREPARE + ["_VAOC_MOVE " + params for params, _ in MOVES]
        cls.snapshots = stack.run_scenario(
            STACK, CONFIG, [{"name": g, "gcode": g} for g in lines])

    def check(self, moves):
        for params, expected in moves:
            with self.subTest(params):
                index = next(i for i, s in enumerate(self.snapshots)
                             if s["name"] == "_VAOC_MOVE " + params)
                before, after = self.snapshots[index - 1:index + 1]
                self.assertIsNone(after["error"])
                for axis in range(3):
                    self.assertAlmostEqual(
                        after["position"][axis] - before["position"][axis],
                        expected[axis], places=6, msg="XYZ"[axis])
                # No steps at all, not even there and back
                xy_steps = sum(
                    motor["travel"] for name, motor in after["steppers"].items()
                    if name in ("stepper_x", "stepper_y", "dual_carriage"))
                self.assertEqual(xy_steps > 0, any(expected[:2]))

    def test_vaoc_is_ready(self):
        self.assertEqual([s["error"] for s in self.snapshots],
                         [None] * (len(PREPARE) + len(MOVES) + 1))
        self.assertEqual(self.snapshots[2]["homed_axes"], "xyz")

    def test_moves_up_to_the_limit(self):
        self.check(WITHIN_LIMIT)

    def test_positive_moves_over_the_limit_are_ignored(self):
        self.check(POSITIVE_OVER_LIMIT)

    def test_negative_moves_over_the_limit_are_ignored(self):
        self.check(NEGATIVE_OVER_LIMIT)

    def test_z_moves_have_no_limit(self):
        self.check(Z_MOVES)


if __name__ == "__main__":
    unittest.main()
