"""The six RatOS commits, re-applied to the pinned Klipper."""
import json
import subprocess
import unittest

import stack
from compare import compare

FIXTURE = stack.ROOT / "tests" / "fixtures" / "plain-mesh"
STEPS = [{"name": g, "gcode": g} for g in (
    "G28", "BED_MESH_CALIBRATE PROFILE=test", "G1 X30 Y30 Z8 F6000",
    "G1 X170 Y150", "BED_MESH_CLEAR", "BED_MESH_PROFILE LOAD=test",
    "BED_MESH_OUTPUT PGP=1", "G1 X40 Y160")]
for _step in STEPS:
    _step["status"] = ["bed_mesh"]

# Interpolates the same uneven bed with one stack's ZMesh and prints it
MATRIX_SCRIPT = """
import sys, json, math
sys.path.insert(0, sys.argv[1] + '/klippy')
import extras.bed_mesh as bed_mesh
out = []
for algo, nx, ny in (('bicubic', 7, 5), ('lagrange', 5, 4), ('bicubic', 40, 40)):
    params = {'min_x': 20., 'max_x': 480., 'min_y': 20., 'max_y': 480.,
              'x_count': nx, 'y_count': ny, 'mesh_x_pps': 2, 'mesh_y_pps': 2,
              'algo': algo, 'tension': .2}
    mesh = bed_mesh.ZMesh(params, 'test')
    mesh.build_mesh([[.1 * math.sin(x * 1.3 + y) for x in range(nx)]
                     for y in range(ny)])
    mesh.set_zero_reference(250., 250.)
    out.append([mesh.get_probed_matrix(), mesh.get_mesh_matrix(),
                [mesh.calc_z(x * 7.1, x * 5.3) for x in range(60)]])
print(json.dumps(out))
"""


def matrices(which):
    return json.loads(subprocess.check_output(
        [str(stack.PYTHON), "-c", MATRIX_SCRIPT,
         str(stack.BUILD / which / "klipper")]))


class BedMeshTest(unittest.TestCase):
    maxDiff = 2000

    def test_same_matrix_as_old_stack(self):
        self.assertEqual(matrices("old"), matrices("new"))

    def test_split_delta_z_0_001_and_log_points_false_are_accepted(self):
        _, log = stack.run("new", FIXTURE, STEPS[:1])
        body = log.rpartition("=======================")[2]
        self.assertNotIn("bed_mesh: generated points", body)

    def test_calibration_matches_old_stack(self):
        old = stack.run_scenario("old", FIXTURE, STEPS)
        new = stack.run_scenario("new", FIXTURE, STEPS)
        self.assertEqual([s["error"] for s in old], [None] * len(old))
        self.assertTrue(old[2]["status"]["bed_mesh"]["mesh_matrix"][0])
        # Klipper changed the wording of this message, not the numbers
        wording = [{"step": "*", "field": "responses.*",
                    "old": "// probe at *", "new": "// probe: at *",
                    "reason": "new wording"}]
        self.assertEqual(compare(old, new, accepted=wording), [])


if __name__ == "__main__":
    unittest.main()
