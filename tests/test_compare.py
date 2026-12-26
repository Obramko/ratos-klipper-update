import copy
import unittest

from compare import compare

SNAPSHOT = {
    "name": "G28", "error": None, "homed_axes": "xyz",
    "position": [1., 2., 3., 0.], "gcode_position": [1., 2., 3., 0.],
    "axis_minimum": [0., 0., 0.], "axis_maximum": [500., 500., 500.],
    "limits": [[0., 500.], [0., 500.], [0., 500.]],
    "carriage_0": "PRIMARY", "carriage_1": "INACTIVE",
    "active_extruder": "extruder", "responses": ["ok"],
    "steppers": {"stepper_x": {"commanded": 5., "mcu": 400, "travel": 900}},
}


class CompareTest(unittest.TestCase):
    def differences(self, change, accepted=(), config="c"):
        new = copy.deepcopy(SNAPSHOT)
        change(new)
        return compare([SNAPSHOT], [new], accepted=accepted, config=config)

    def test_equal_snapshots_have_no_differences(self):
        self.assertEqual(self.differences(lambda s: None), [])

    def test_one_step_is_tolerated(self):
        self.assertEqual(self.differences(
            lambda s: s["steppers"]["stepper_x"].update(mcu=401)), [])

    def test_two_steps_are_reported(self):
        found = self.differences(
            lambda s: s["steppers"]["stepper_x"].update(mcu=402))
        self.assertEqual(len(found), 1)
        self.assertIn("stepper_x.mcu", found[0])

    def test_changed_error_mode_limit_and_position_are_reported(self):
        for key, value in (("error", "Move out of range"),
                           ("carriage_1", "MIRROR"), ("homed_axes", "xy"),
                           ("limits", [[0., 445.], [0., 500.], [0., 500.]]),
                           ("position", [1., 2., 3.01, 0.])):
            found = self.differences(lambda s: s.update({key: value}))
            self.assertTrue(found, key)
            self.assertIn(key, found[0])

    def test_missing_stepper_and_missing_step_are_reported(self):
        self.assertTrue(self.differences(lambda s: s["steppers"].clear()))
        self.assertTrue(compare([SNAPSHOT, SNAPSHOT], [SNAPSHOT]))

    def test_nan_is_reported(self):
        self.assertTrue(self.differences(lambda s: s["steppers"][
            "stepper_x"].update(commanded=float("nan"))))

    def test_accepted_difference_needs_same_step_and_field(self):
        rule = {"config": "c*", "step": "G28", "field": "homed_axes",
                "old": "xyz", "new": "xy", "reason": "why"}

        def change(s):
            s["homed_axes"] = "xy"
        self.assertEqual(self.differences(change, [rule]), [])
        self.assertTrue(self.differences(change, [dict(rule, step="G29")]))
        self.assertTrue(self.differences(change, [dict(rule, new="x")]))
        self.assertTrue(self.differences(change, [rule], config="d"))


if __name__ == "__main__":
    unittest.main()
