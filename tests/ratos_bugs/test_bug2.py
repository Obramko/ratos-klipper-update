"""RatOS bug 2: the unused module vaoc_led.py crashes when it is loaded.

It loads Klipper's "led" object and calls its setup_helper(). Klipper removed
both in August 2024, so the first of the two calls already fails. RatOS had
registered the module, as an experiment, for two weeks in September 2024 only;
the VAOC light is a stock [neopixel vaoc_led]. The fix removes the file.
Run from tests/: python -m unittest ratos_bugs.test_bug2
"""
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stack

STACK = "bug2"
CONFIG = "v-core-4-idex-owner"
CHECKOUT = stack.ROOT / "upstream" / "bugs" / "2"
# PE12 is a free pin of the Octopus
SECTION = "[vaoc_led test]\npin: PE12\nchain_count: 6\n"
STEPS = [{"name": g, "gcode": g} for g in (
    "_LED_VAOC_ON", "SET_LED LED=vaoc_led RED=0.5 GREEN=0.2 BLUE=0.1",
    "_LED_VAOC_OFF", "G28", "G1 X100 Y100 F6000")]


class VaocLedModuleTest(unittest.TestCase):
    maxDiff = 3000

    def start_with_section(self, name):
        with self.assertRaises(stack.KlippyFailed) as caught:
            stack.run_scenario(name, CONFIG, [], SECTION)
        return str(caught.exception)

    def test_original_module_crashes(self):
        """The unpatched RatOS in build/old is the reference."""
        log = self.start_with_section("old")
        self.assertIn("vaoc_led.py", log)
        self.assertIn("Unable to load module 'led'", log)

    def test_section_is_refused_with_a_config_error(self):
        log = self.start_with_section(STACK)
        self.assertNotIn("Unable to load module 'led'", log)
        self.assertIn("Section 'vaoc_led test' is not a valid config section",
                      log)

    def test_nothing_refers_to_the_module(self):
        self.assertFalse(
            (CHECKOUT / "configuration/klippy/vaoc_led.py").exists())
        # --cached also finds what the sparse checkout leaves out
        found = subprocess.run(
            ["git", "-C", str(CHECKOUT), "grep", "--cached", "-nE",
             r"\[vaoc_led|klippy/vaoc_led|vaoc_led\.py|register_vaoc_led"
             r"|\[\"vaoc_led|VaocNeoPixel|setup_helper"],
            stdout=subprocess.PIPE, text=True)
        self.assertEqual((found.returncode, found.stdout), (1, ""))

    def test_stock_vaoc_light_works_as_before(self):
        old = stack.run_scenario("old", CONFIG, STEPS)
        new = stack.run_scenario(STACK, CONFIG, STEPS)
        self.assertEqual([s["error"] for s in new], [None] * len(new))
        self.assertEqual(old, new)


if __name__ == "__main__":
    unittest.main()
