"""RatOS's homing override and named offsets on the ported stack."""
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
