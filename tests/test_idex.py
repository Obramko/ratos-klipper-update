"""Carriage modes, limits and tool changes of the ported kinematics.

The long scenarios of every printer are compared by differential.py. These
tests cover states that are easy to get wrong and would crash two toolheads.
"""
import random
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import stack
from compare import compare, load_accepted

OWNER = "v-core-4-idex-owner"
SAFE_70 = "v-core-4-idex-500-safe70"


def steps(*lines):
    return [{"name": line, "gcode": line} for line in lines]


def both(config, scenario, extra_config="", probed=False):
    """Run on both stacks; return (old, new, differences)."""
    with ThreadPoolExecutor(2) as pool:
        old, new = pool.map(
            lambda s: stack.run_scenario(s, config, scenario, extra_config),
            ("old", "new"))
    return old, new, compare(old, new, accepted=load_accepted(),
                             config=config, probed=probed)


def modes(snapshot):
    return snapshot["carriage_0"], snapshot["carriage_1"]


def random_steps(seed, size, count):
    """Mode changes at random places, with moves up to and over the limits."""
    rng = random.Random(seed)
    result = steps("G28", "G90")
    while len(result) < count:
        x = rng.choice((rng.uniform(-70, size + 70), rng.uniform(80, 200),
                        rng.uniform(size - 200, size - 80)))
        result += rng.choice((
            steps("G1 X%.3f F30000" % x),
            steps("G1 X%.3f F30000" % x),
            steps("G1 X%.3f Y%.3f F30000" % (x, rng.uniform(0, size))),
            steps("SET_DUAL_CARRIAGE CARRIAGE=%d MODE=%s" % (
                rng.randint(0, 1), rng.choice(("PRIMARY", "PRIMARY", "COPY",
                                               "MIRROR")))),
            steps("SET_DUAL_CARRIAGE CARRIAGE=1 MODE=%s" % (
                rng.choice(("COPY", "MIRROR")),)),
            steps("SAVE_DUAL_CARRIAGE_STATE"),
            steps("RESTORE_DUAL_CARRIAGE_STATE"),
        ))
        if rng.random() < .01:
            result += steps("G28 X")
    return result


class IdexTest(unittest.TestCase):
    maxDiff = 3000

    def test_copy_from_t1_primary_makes_carriage_0_primary(self):
        for mode in ("COPY", "MIRROR"):
            old, new, found = both(OWNER, steps(
                "G28", "SET_DUAL_CARRIAGE CARRIAGE=1", "G1 X300 F6000",
                "SET_DUAL_CARRIAGE CARRIAGE=1 MODE=" + mode, "G1 X20",
                "G1 X-59", "G1 X245"))
            self.assertEqual(found, [])
            self.assertEqual(modes(new[3]), ("INACTIVE", "PRIMARY"))
            self.assertEqual(modes(new[4]), ("PRIMARY", mode))

    def test_copy_on_carriage_0_is_refused(self):
        old, new, found = both(OWNER, steps(
            "G28", "SET_DUAL_CARRIAGE CARRIAGE=0 MODE=COPY",
            "SET_DUAL_CARRIAGE CARRIAGE=1",
            "SET_DUAL_CARRIAGE CARRIAGE=0 MODE=COPY",
            "SET_DUAL_CARRIAGE CARRIAGE=0 MODE=MIRROR"))
        self.assertEqual(found, [])
        for index, mode in ((2, "COPY"), (4, "COPY"), (5, "MIRROR")):
            self.assertEqual(new[index]["error"], "Mode=%s is not supported"
                             " for carriage=0" % mode)
        self.assertEqual(modes(new[5]), ("INACTIVE", "PRIMARY"))

    def test_copy_with_x_unhomed_changes_no_mode(self):
        old, new, found = both(OWNER, steps(
            "SET_DUAL_CARRIAGE CARRIAGE=1",
            "SET_DUAL_CARRIAGE CARRIAGE=1 MODE=COPY",
            "SET_DUAL_CARRIAGE CARRIAGE=1 MODE=MIRROR"))
        self.assertEqual(found, [])
        self.assertIn("must be homed", new[2]["error"])
        self.assertEqual(modes(new[3]), ("INACTIVE", "PRIMARY"))

    def test_carriages_are_also_known_by_name(self):
        # Klipper's own names for them; the phase correction plugin uses them
        new = stack.run_scenario("new", OWNER, steps(
            "G28", "SET_DUAL_CARRIAGE CARRIAGE=dual_carriage",
            "SET_DUAL_CARRIAGE CARRIAGE=x",
            "SET_DUAL_CARRIAGE CARRIAGE=dual_carriage MODE=COPY",
            "SET_DUAL_CARRIAGE CARRIAGE=x MODE=COPY"))
        self.assertEqual([s["error"] for s in new[:5]], [None] * 5)
        self.assertEqual([modes(s) for s in new[2:5]], [
            ("INACTIVE", "PRIMARY"), ("PRIMARY", "INACTIVE"),
            ("PRIMARY", "COPY")])
        self.assertIn("not supported", new[5]["error"])

    def test_limits_match_old_stack_randomized(self):
        states = refused = 0
        for seed, (config, size) in enumerate((
                (OWNER, 500), (SAFE_70, 500), ("v-core-4-idex-300", 300),
                ("v-core-4-1-idex-500-safe61.85", 500))):
            old, new, found = both(config, random_steps(seed, size, 350))
            self.assertEqual(found, [], config)
            states += len(new)
            refused += sum(s["error"] is not None for s in new)
        self.assertGreater(states, 1000)
        self.assertGreater(refused, 200)

    def test_restore_without_move_keeps_modes_and_limits(self):
        # The new Klipper sets the position again here and so drops a fraction
        # of a step. RatOS itself never uses this command.
        scenario = steps("G28", "G90")
        rng = random.Random(5)
        for _ in range(25):
            scenario += steps(
                "SET_DUAL_CARRIAGE CARRIAGE=%d" % rng.randint(0, 1),
                "G1 X%.3f F30000" % rng.uniform(150, 350),
                "SET_DUAL_CARRIAGE CARRIAGE=1 MODE=%s" % rng.choice(
                    ("PRIMARY", "COPY", "MIRROR")),
                "SAVE_DUAL_CARRIAGE_STATE", "SET_DUAL_CARRIAGE CARRIAGE=0",
                "G1 X%.3f F30000" % rng.uniform(100, 200),
                "RESTORE_DUAL_CARRIAGE_STATE MOVE=0")
        old, new, _ = both(OWNER, scenario)
        for a, b in zip(old, new):
            self.assertEqual((a["error"], modes(a)), (b["error"], modes(b)))
            for x, y in zip(a["limits"][0] + a["position"],
                            b["limits"][0] + b["position"]):
                self.assertAlmostEqual(x, y, 5, a["name"])
            for name in a["steppers"]:
                self.assertAlmostEqual(
                    a["steppers"][name]["mcu"], b["steppers"][name]["mcu"],
                    delta=8, msg=a["name"])

    def test_carriages_never_come_closer_than_safe_distance(self):
        for config, size, safe in ((OWNER, 500, 55), (SAFE_70, 500, 70)):
            new = stack.run_scenario("new", config,
                                     random_steps(99, size, 300))
            for snap in new:
                if "x" not in snap["homed_axes"]:
                    continue
                s = snap["steppers"]
                y = s["stepper_y"]["commanded"]
                gap = (s["dual_carriage"]["commanded"] + y
                       - (s["stepper_x"]["commanded"] - y))
                self.assertGreater(gap, safe - .02, snap["name"])

    def test_error_inside_toolchange_then_g28(self):
        old, new, found = both(OWNER, steps(
            "G28", "T1 X9999 Y100", "G1 X200 F6000", "T0", "G28",
            "T1", "T0 X100 Y9999", "G28", "G1 X100 Y100 F6000"))
        self.assertEqual(found, [])
        self.assertIsNotNone(new[2]["error"])

    def test_home_again_with_t1_active(self):
        old, new, found = both(OWNER, steps(
            "G28", "T1", "G28 X", "G1 X200 F6000", "T1", "G28", "T1",
            "IDEX_COPY", "G28 X", "SET_DUAL_CARRIAGE CARRIAGE=1", "G28 X"))
        self.assertEqual(found, [])

    def test_limits_follow_changed_position_max(self):
        extra = ("[dual_carriage]\nposition_max: 562\n"
                 "position_endstop: 562\n[stepper_x]\nposition_max: 498\n")
        old, new, found = both(OWNER, steps(
            "G28", "G1 X498 F6000", "G1 X498.1",
            "SET_DUAL_CARRIAGE CARRIAGE=1", "G1 X561.9", "G1 X562.1",
            "SET_DUAL_CARRIAGE CARRIAGE=1 MODE=COPY", "G1 X-30", "G1 X100"),
            extra)
        self.assertEqual(found, [])
        self.assertIsNone(new[5]["error"])
        self.assertIsNotNone(new[6]["error"])

    def test_dc_endstop_file_matches_old_stack(self):
        files = []
        scenario = steps(
            "SAVE_VARIABLE VARIABLE=idex_xoffset VALUE=0.123",
            "SAVE_VARIABLE VARIABLE=idex_xcontrolpoint VALUE=251.5",
            "SAVE_VARIABLE VARIABLE=idex_ycontrolpoint VALUE=510.25",
            "CONFIGURE_DC_ENDSTOP")
        for which in ("old", "new"):
            with tempfile.TemporaryDirectory(dir=stack.BUILD / "run") as tmp:
                stack.run(which, "v-core-4-idex-500", scenario,
                          keep=Path(tmp) / "k")
                generated = (Path(tmp) / "k/printer_data/config"
                             / "ratos_generated" / "dc-endstop.cfg")
                files.append(generated.read_text())
        self.assertEqual(files[0], files[1])
        self.assertIn("position_endstop", files[1])

    def test_vaoc_start_and_end_match_reference(self):
        old, new, found = both(OWNER, steps(
            "G28", "_VAOC_START", "_VAOC_SET_TOOL T=1", "_VAOC_SET_TOOL T=0",
            "_VAOC_MOVE X=1 Y=1", "_VAOC_END", "G28"))
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
