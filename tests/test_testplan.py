"""Run the commands of TESTPLAN.md, in order, on both stacks."""
import re
import unittest

import stack
from test_idex import OWNER, both, steps


def plan():
    """[(command, must it be refused)] of every gcode block in the file."""
    text = (stack.ROOT / "TESTPLAN.md").read_text()
    return [(line, bool(refused)) for refused, block in re.findall(
                r"^```gcode( refused)?\n(.*?)^```$", text, re.M | re.S)
            for line in block.strip().splitlines()]


class TestPlanTest(unittest.TestCase):
    maxDiff = 3000

    def test_commands_do_what_the_plan_says(self):
        commands = plan()
        self.assertGreater(len(commands), 60)
        old, new, found = both(OWNER, steps(*(c for c, _ in commands)),
                               probed=True)
        self.assertEqual(
            [(c, s["error"]) for (c, refused), s in zip(commands, new[1:])
             if bool(s["error"]) != refused], [])
        # Klipper v0.14.0 lists endstops by the full stepper name
        self.assertEqual([f for f in found if "QUERY_ENDSTOPS" not in f], [])


if __name__ == "__main__":
    unittest.main()
