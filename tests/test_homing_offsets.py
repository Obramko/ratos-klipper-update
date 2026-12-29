"""RatOS's homing override and named offsets on the ported stack."""
import re
import unittest

import stack
from test_idex import OWNER, both, steps

Z_HOP_ONLY = [{"name": "motor off", "call": "motor_off"}]


def with_offsets(lines):
    result = [dict(s) if isinstance(s, dict) else s
              for s in lines]
    for step in result:
        step["status"] = ["named_offsets"]
    return result


class HomingOffsetsTest(unittest.TestCase):
    maxDiff = 3000

    def test_z_is_unhomed_after_hop(self):
        # G28 X lifts an unhomed Z first; Z must not count as homed after it
        for config in (OWNER, "v-core-4-300"):
            old, new, found = both(config, steps("G28 X", "G1 Z5", "G28 Y",
                                                 "G1 Z5"))
            self.assertEqual(found, [])
            self.assertEqual(new[1]["homed_axes"], "x")
            self.assertGreater(new[1]["position"][2], 0)
            self.assertIn("Must home axis first", new[2]["error"])
            self.assertEqual(new[3]["homed_axes"], "xy")

    def test_metal_under_the_probe_stops_z_homing(self):
        # The spatula test of TESTPLAN.md: held level with the nozzle or a
        # bit lower it looks like the bed, closer to the coil it is outside
        # of Beacon's calibration. Then homing must fail, not go on with an
        # infinite position.
        for distance, homed in ((1, "xyz"), (-1, "")):
            obstacle = "obstacle %d" % distance
            old, new, found = both(OWNER, (
                steps("G28 X", "G28 Y") + [{"name": obstacle,
                                            "call": obstacle}]
                + steps("G28 Z", "M400")
                + [{"name": "obstacle off", "call": "obstacle off"}]
                + steps("G28")), probed=True)
            for result in (old, new):
                self.assertEqual(result[4]["homed_axes"], homed)
                self.assertEqual(bool(result[4]["error"]), not homed)
                self.assertGreater(result[4]["gap"], 19.)
                self.assertIsNone(result[7]["error"])
                self.assertAlmostEqual(result[7]["gap"], 15., 1)

    def test_vaoc_nozzle_switch(self):
        # Offline the switch always triggers at the end of the move, so this
        # compares the moves, the samples and the results, not the trigger.
        probe = steps(
            "G28", "G90", "G1 X200 Y30 Z50 F6000", "Z_OFFSET_QUERY_PROBE",
            "_VAOC_Z_OFFSET_PROBE_CURRENT_POSITION", "G1 Z50",
            "_VAOC_Z_OFFSET_PROBE_SAVE_PROBE_RESULT",
            "Z_OFFSET_PROBE_ACCURACY SAMPLES=4", "G1 X300 Z50", "G28 X",
            "Z_OFFSET_PROBE", "G28 Z")
        for step in probe:
            step["status"] = ["z_offset_probe"]
        old, new, found = both(OWNER, probe)
        self.assertEqual([f for f in found if "probe at" not in f], [])
        self.assertIsNone(new[5]["error"])
        self.assertIn("last_z_result", new[5]["status"]["z_offset_probe"])
        self.assertLess(new[5]["position"][2], 50.)
        # The same with the right toolhead
        old, new, found = both(OWNER, steps(
            "G28", "SET_DUAL_CARRIAGE CARRIAGE=1", "G90",
            "G1 X350 Y30 Z50 F6000", "Z_OFFSET_PROBE", "G1 Y60 Z50"))
        self.assertEqual(found, [])

    def test_position_is_read_back_from_the_motors(self):
        # On the printer a trigger in the middle of a move is turned into a
        # position this way; offline every trigger is at the end of a move.
        # The right carriage starts at its end: COPY can only go left from
        # there, and MIRROR only right.
        for select, x in (("CARRIAGE=0", 80), ("CARRIAGE=1", 350),
                          ("CARRIAGE=1 MODE=COPY", 60),
                          ("CARRIAGE=1 MODE=MIRROR", 80)):
            old, new, found = both(OWNER, steps(
                "G28", "G90", "G1 X70 F6000", "SET_DUAL_CARRIAGE " + select,
                "G1 X%d Y130 Z50" % x, "GET_POSITION"))
            self.assertEqual(found, [])
            read = re.search(r"kinematic: X:(\S+) Y:(\S+)",
                             "\n".join(new[6]["responses"]))
            self.assertIsNone(new[5]["error"])
            for value, wanted in zip(read.groups(), (x, 130)):
                self.assertAlmostEqual(float(value), wanted, delta=.0125)

    def test_overrun_after_the_switch_is_taken_back(self):
        # Each toolboard reads the switch of its carriage, but the motors are
        # on the control board and stop a few milliseconds later.
        lines = steps("G28 X", "G28 Y", "G90", "G1 X200 F6000",
                      "SET_DUAL_CARRIAGE CARRIAGE=1", "G1 X350")
        travel = []
        for seconds in ("0", "0.025"):
            call = "overrun " + seconds
            old, new, found = both(OWNER, [{"name": call, "call": call}]
                                   + lines)
            self.assertEqual(found, [])
            self.assertEqual([s["error"] for s in new], [None] * len(new))
            self.assertEqual(new[-1]["position"][:2], [350., 250.])
            travel.append([new[-1]["steppers"][name]["mcu"] for name in
                           ("stepper_x", "dual_carriage", "stepper_y")])
        # The motors really did go further
        for exact, overrun in zip(*travel):
            self.assertGreater(abs(exact - overrun), 50)

    def test_motor_off_resets_offsets_without_error(self):
        old, new, found = both(OWNER, with_offsets(
            steps("G28", "SET_NAMED_OFFSET NAME=toolhead_alignment X=1 Y=2"
                  " Z=.1", "SET_NAMED_OFFSET NAME=user_probe_z_offset Z=.05")
            + Z_HOP_ONLY
            + steps("G28", "SET_NAMED_OFFSET NAME=idex_mode X=5", "M84")))
        self.assertEqual(found, [])
        offsets = [s["status"]["named_offsets"] for s in new[1:]]
        self.assertEqual(offsets[2]["combined_offset"][:2], [1, 2])
        self.assertEqual(offsets[3]["toolhead_alignment"], [0, 0, 0, 0])
        self.assertEqual(offsets[3]["user_probe_z_offset"], [0, 0, .05, 0])
        self.assertEqual(offsets[6]["idex_mode"], [0, 0, 0, 0])

    def test_named_offset_moves_match_reference(self):
        old, new, found = both(OWNER, with_offsets(steps(
            "G28", "G90", "G1 X100 Y100 Z10 F6000",
            "SET_NAMED_OFFSET NAME=toolhead_alignment X=1.5 Y=-2 Z=.2 MOVE=1",
            "G1 X120", "SAVE_GCODE_STATE NAME=a",
            "SET_NAMED_OFFSET NAME=idex_mode X_ADJUST=10 MOVE=1 MOVE_SPEED=50",
            "G1 X130 Y130", "RESTORE_GCODE_STATE NAME=a MOVE=1", "G1 X100",
            "RESET_NAMED_OFFSET NAME=toolhead_alignment MOVE=1",
            "RESET_NAMED_OFFSET EVENT=end_print",
            "SET_NAMED_OFFSET NAME=wrong X=1", "GET_POSITION",
            "GET_NAMED_OFFSETS VERBOSE=1",
            "RESPOND MSG=\"offset {printer.named_offsets.combined_offset.x}\""
        )))
        self.assertEqual(found, [])
        self.assertAlmostEqual(new[4]["position"][0], 101.5)

    def test_offsets_are_readable_by_name_in_macros(self):
        extra = ("[gcode_macro _READ]\ngcode:\n  {% set o = "
                 "printer.named_offsets.toolhead_alignment %}\n"
                 "  RESPOND MSG=\"{o.x} {o.y} {o.z} {o.e}\"\n")
        new = stack.run_scenario("new", OWNER, steps(
            "SET_NAMED_OFFSET NAME=toolhead_alignment X=1 Y=2 Z=3 E=4",
            "_READ"), extra)
        self.assertIn("1.0 2.0 3.0 4.0", " ".join(new[2]["responses"]))


if __name__ == "__main__":
    unittest.main()
