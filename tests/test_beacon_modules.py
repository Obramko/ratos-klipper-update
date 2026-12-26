"""RatOS modules that read Beacon's results on the ported stack.

Klipper's probe results changed from [x, y, z] to a tuple that has both the
raw nozzle height (test_z) and the height minus the probe offset (bed_z).
RatOS subtracts the offset itself, so a mix-up moves the nozzle 2 mm.
"""
import re
import unittest

import stack
from test_idex import OWNER, both as run_both, steps

CONFIGS = (OWNER, "v-core-4-400")
CENTRE = "G1 X200 Y200 Z5 F6000"


def both(*args):
    return run_both(*args, probed=True)


def watch(*lines, objects=("named_offsets",)):
    return [dict(s, status=list(objects)) for s in steps(*lines)]


def correction(snapshot):
    return snapshot["status"]["named_offsets"]["true_zero_correction"][2]


class BeaconModulesTest(unittest.TestCase):
    maxDiff = 3000

    def test_proximity_z_subtracts_offset_once(self):
        # The compensation mesh is contact height minus proximity height
        for config in ("v-core-4-idex-300", "v-core-4-300"):
            old, new, found = both(config, watch(
                # Heat soak watches live samples, which do not exist offline
                "SET_GCODE_VARIABLE MACRO=RatOS"
                " VARIABLE=beacon_adaptive_heat_soak VALUE=False",
                "G28", "BEACON_CREATE_SCAN_COMPENSATION_MESH BED_TEMP=60"
                " PROFILE=c", objects=("bed_mesh",)))
            self.assertEqual(found, [])
            points = new[3]["status"]["bed_mesh"]["profiles"]["c"]["points"]
            self.assertLess(max(abs(z) for row in points for z in row), .5)

    def test_contact_z_equals_old_format(self):
        for config in CONFIGS:
            old, new, found = both(config, watch(
                "G28", CENTRE, "BEACON_AUTO_CALIBRATE", "G1 Z5"))
            self.assertEqual(found, [])
            self.assertIsNone(new[3]["error"])
            self.assertLess(correction(new[3]), 0)
            self.assertGreater(correction(new[3]), -.15)

    def test_true_zero_cleared_after_g28_z(self):
        for config in CONFIGS:
            old, new, found = both(config, watch(
                "G28", CENTRE,
                "SET_NAMED_OFFSET NAME=true_zero_correction Z=-.05",
                "G28 Z", "G1 Z5",
                "SET_NAMED_OFFSET NAME=true_zero_correction Z=-.05", "G28"))
            self.assertEqual(found, [])
            self.assertAlmostEqual(correction(new[3]), -.05)
            self.assertEqual([correction(new[i]) for i in (4, 7)], [0, 0])

    def test_true_zero_kept_after_g28_x(self):
        old, new, found = both(OWNER, watch(
            "G28", "SET_NAMED_OFFSET NAME=true_zero_correction Z=-.05",
            "G28 X", "G28 Y"))
        self.assertEqual(found, [])
        self.assertAlmostEqual(correction(new[4]), -.05)

    def test_active_toolhead_detection(self):
        # The probed area depends on the nozzle of the active toolhead
        extra = "[extruder1]\nnozzle_diameter: 0.8\n"
        for select, size in (("G4 P1", "1.000"),
                             ("SET_DUAL_CARRIAGE CARRIAGE=1", "2.000")):
            found = []
            for which in ("old", "new"):
                _, log = stack.run(which, OWNER, steps(
                    "G28", CENTRE, select, CENTRE, "BEACON_AUTO_CALIBRATE"),
                    extra)
                body = log.rpartition("=======================")[2]
                found.append(re.findall(r"nozzle_tip_dia: ([\d.]+)", body))
            self.assertEqual(found, [[size]] * 2)

    def test_probe_clean_steps_by_the_active_nozzle(self):
        extra = "[extruder1]\nnozzle_diameter: 0.8\n"
        for select, spacing in (("G4 P1", 1.),
                                ("SET_DUAL_CARRIAGE CARRIAGE=1", 2.)):
            old, new, found = both(OWNER, steps(
                "G28", select, "BEACON_PROBE_CLEAN X=350 Y=250 COUNT=3"),
                extra)
            self.assertEqual(found, [])
            self.assertIsNone(new[-1]["error"])
            self.assertAlmostEqual(new[-1]["position"][0],
                                   350. + 2 * spacing, 5)

    def test_zero_reference_can_be_moved(self):
        old, new, found = both(OWNER, watch(
            "G28", "BED_MESH_CALIBRATE PROFILE=p",
            "SET_ZERO_REFERENCE_POSITION X=100 Y=120",
            objects=("bed_mesh",)))
        self.assertEqual(found, [])
        self.assertIsNone(new[3]["error"])


if __name__ == "__main__":
    unittest.main()
