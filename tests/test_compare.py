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

    def test_numbers_in_messages_are_compared_as_numbers(self):
        def responses(old, new):
            return compare([dict(SNAPSHOT, responses=[old])],
                           [dict(SNAPSHOT, responses=[new])])
        self.assertEqual(responses("z = 0.186895 mm", "z = 0.186890 mm"), [])
        self.assertEqual(responses("z=-0.000003", "z=0.000004"), [])
        self.assertEqual(len(responses("z = 0.186895", "z = 0.186995")), 1)
        self.assertEqual(len(responses("point 1 of 9", "point 2 of 9")), 1)
        self.assertEqual(len(responses("z = 1.0", "y = 1.0")), 1)

    def test_accepted_lost_and_extra_messages_together(self):
        rules = [{"step": "G28", "field": "responses.+", "new": "// probe *",
                  "reason": "r"},
                 {"step": "G28", "field": "responses.-", "old": "// points",
                  "reason": "r"}]
        old = [dict(SNAPSHOT, responses=["a 1.0", "// points", "b 2.0"])]
        new = [dict(SNAPSHOT, responses=["// probe 1", "a 1.0", "b 2.0"])]
        self.assertEqual(compare(old, new, accepted=rules), [])
        new[0]["responses"][2] = "b 2.1"
        self.assertEqual(len(compare(old, new, accepted=rules)), 1)

    def test_probed_heights_may_differ_by_one_z_step(self):
        def z(commanded, mcu, message, height=0., x=0.):
            return [{"name": "s", "position": [x, 0., commanded, 0.],
                     "steppers": {"stepper_z1": {"commanded": commanded,
                                                 "mcu": mcu}},
                     "responses": [message],
                     "status": {"bed_mesh": {"points": [[height]]}}}]
        old = z(1., 800, "z=1.000000, correction 1.0 um")
        near = z(1.0012, 802, "z=1.001200, correction 1.9 um", .0012)
        self.assertGreater(len(compare(old, near)), 3)
        self.assertEqual(compare(old, near, probed=True), [])
        for far in (z(1.0016, 800, "z=1.000000, correction 1.0 um"),
                    z(1., 803, "z=1.000000, correction 1.0 um"),
                    z(1., 800, "z=1.001600, correction 1.0 um"),
                    z(1., 800, "z=1.000000, correction 2.6 um"),
                    z(1., 800, "z=1.000000, correction 1.0 um", .0016),
                    z(1., 800, "z=1.000000, correction 1.0 um", x=.001)):
            self.assertNotEqual(compare(old, far, probed=True), [])

    def test_accepted_extra_message_does_not_shift_the_others(self):
        rule = [{"step": "G28", "field": "responses.+", "new": "// probe *",
                 "reason": "r"}]

        def change(s):
            s["responses"] = ["// probe at 1 is z=2", "ok"]
        self.assertEqual(self.differences(change, rule), [])
        self.assertEqual(len(self.differences(change)), 2)

        def lost(s):
            s["responses"] = ["// probe at 1 is z=2"]
        self.assertEqual(len(self.differences(lost, rule)), 1)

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

    def test_accepted_difference_can_have_a_limit(self):
        rule = {"config": "c*", "step": "G28", "field": "steppers.*.mcu",
                "within": 13, "reason": "why"}

        def change(steps):
            return lambda s: s["steppers"]["stepper_x"].update(
                mcu=s["steppers"]["stepper_x"]["mcu"] + steps)
        self.assertEqual(self.differences(change(-13), [rule]), [])
        self.assertTrue(self.differences(change(14), [rule]))


if __name__ == "__main__":
    unittest.main()
