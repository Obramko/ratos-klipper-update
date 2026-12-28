"""Every status can be sent to Mainsail with Klipper v0.14.0's new encoder."""
import unittest
from concurrent.futures import ThreadPoolExecutor

import stack
from test_idex import OWNER, steps

CHECK = steps("STATUS_CHECK")
COMMANDS = steps(
    "G28", "Z_TILT_ADJUST", "BED_MESH_CALIBRATE PROFILE=default",
    "G90", "G1 X150 Y150 Z20 F6000", "BEACON_AUTO_CALIBRATE", "PROBE",
    "BEACON_QUERY", "BEACON_OFFSET_COMPARE", "BEACON_POKE",
    "SET_DUAL_CARRIAGE CARRIAGE=1 MODE=PRIMARY", "SET_GCODE_OFFSET Z=0.1")


class StatusEncodingTest(unittest.TestCase):
    def check(self, config):
        scenario = list(CHECK)
        for command in COMMANDS:
            scenario += [command] + CHECK
        results = stack.run_scenario("new", config, scenario,
                                     "[statuscheck]\n")
        lines = [line for result in results[1:]
                 for line in result["responses"] if "statuses" in line]
        self.assertEqual(len(lines), len(COMMANDS) + 1)
        for line in lines:
            self.assertRegex(
                line, r"msgspec\S* encoded \d{2,} statuses, failed: none$")
        return results

    def test_all_statuses(self):
        configs = (OWNER, "v-core-4-300", "v-core-4-1-hybrid-300")
        with ThreadPoolExecutor(3) as pool:
            for config, error in zip(configs, pool.map(self.attempt, configs)):
                with self.subTest(config=config):
                    self.assertIsNone(error)

    def attempt(self, config):
        try:
            results = self.check(config)
            if config == OWNER:
                # The commands themselves have to work for this to say much
                self.assertEqual({r["name"]: r["error"] for r in results
                                  if r["error"]}, {})
        except (AssertionError, stack.KlippyFailed) as e:
            return "%s: %s" % (config, e)


if __name__ == "__main__":
    unittest.main()
