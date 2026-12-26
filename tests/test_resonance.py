"""RatOS's vibration commands on the ported stack."""
import unittest

from test_idex import OWNER, both, steps

LIMITS = ("max_velocity", "max_accel", "minimum_cruise_ratio")


class ResonanceTest(unittest.TestCase):
    maxDiff = 3000

    def run_both(self, *lines):
        result = [dict(s, status=["toolhead"]) for s in steps(*lines)]
        old, new, found = both(OWNER, result)
        # The rest of the toolhead status is about time and buffers
        found = [f for f in found if " status.toolhead." not in f or any(
            key in f for key in LIMITS)]
        return old, new, found

    def test_oscillate_makes_the_same_moves(self):
        old, new, found = self.run_both(
            "G28", "G1 X200 Y200 Z20 F6000", "OSCILLATE AXIS=x FREQ=60 TIME=1",
            "OSCILLATE AXIS=y FREQ=33 TIME=2",
            "OSCILLATE AXIS=1,1 FREQ=47 TIME=1", "G1 X100 Y100")
        self.assertEqual([s["error"] for s in new], [None] * len(new))
        # Klipper's axis names got a third number
        self.assertEqual([f for f in found if "Completed resonance" not in f],
                         [])

    def test_generate_resonances_stays_in_place(self):
        # The sweep itself is Klipper's code. It used to brake backwards at
        # the end and now brakes forwards, so it ends a little further on.
        old, new, found = self.run_both(
            "G28", "G1 X200 Y200 Z20 F6000",
            "GENERATE_RESONANCES AXIS=x FREQ_START=30 FREQ_END=40",
            "GENERATE_RESONANCES AXIS=y FREQ_START=30 FREQ_END=40",
            "GENERATE_RESONANCES AXIS=1,-1 FREQ_START=60 FREQ_END=65")
        self.assertEqual([s["error"] for s in new], [None] * len(new))
        for a, b in zip(old, new):
            for x, y in zip(a["position"], b["position"]):
                self.assertAlmostEqual(x, y, delta=1.)
            for name in a["steppers"]:
                x, y = [s["steppers"][name]["travel"] for s in (a, b)]
                self.assertAlmostEqual(x, y, delta=100 + .002 * x)

    def test_acceleration_limit_restored(self):
        old, new, found = self.run_both(
            "G28", "G1 X200 Y200 Z20 F6000",
            "SET_VELOCITY_LIMIT VELOCITY=321 ACCEL=4321"
            " MINIMUM_CRUISE_RATIO=.4",
            "OSCILLATE AXIS=x FREQ=60", "GENERATE_RESONANCES AXIS=y"
            " FREQ_START=30 FREQ_END=33")
        for snap in new[4:]:
            toolhead = snap["status"]["toolhead"]
            self.assertEqual(
                [toolhead[k] for k in LIMITS],
                [321, 4321, .4])

    def test_z_is_still_refused(self):
        # Klipper learned to shake Z; with RatOS's X and Y values that would
        # be far too much for the bed
        old, new, found = self.run_both(
            "G28", "G1 X200 Y200 Z20 F6000", "OSCILLATE AXIS=z FREQ=30",
            "GENERATE_RESONANCES AXIS=z", "OSCILLATE AXIS=0,0,1 FREQ=30")
        self.assertEqual(found, [])
        for snap in new[3:]:
            self.assertIn("Invalid format of axis", snap["error"])


if __name__ == "__main__":
    unittest.main()
