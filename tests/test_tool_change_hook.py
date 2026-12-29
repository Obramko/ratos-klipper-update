"""The user hook for tool changes, and the Spoolman macros that use it.

The macros are the block for printer.cfg in USAGE.md, so that what the guide
says is what was tested.
"""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import scenarios
import stack

OWNER = "v-core-4-idex-owner"
HOOK = "_USER_AFTER_TOOLCHANGE"
COLD_EXTRUSION = """
[extruder]
min_extrude_temp: 0
[extruder1]
min_extrude_temp: 0
"""
REPORT = COLD_EXTRUSION + """
[gcode_macro _USER_AFTER_TOOLCHANGE]
gcode:
  {action_respond_info("HOOK T%s %s E%.1f" % (
    params.TOOLHEAD, printer.toolhead.extruder, printer.toolhead.position.e))}
"""


def steps(*lines):
    return [{"name": line, "gcode": line} for line in lines]


def usage_macros():
    """The blocks with the hook in USAGE.md: Spoolman's and the example."""
    text = (stack.ROOT / "USAGE.md").read_text()
    spoolman, example = [
        block for block in re.findall(r"```ini\n(.*?)```", text, re.S)
        if "[gcode_macro %s]" % HOOK in block]
    return spoolman, example


class HookTest(unittest.TestCase):
    maxDiff = 3000

    def hooks(self, *lines):
        """What the hook reported in each step: (toolhead, extruder, E)."""
        snaps = stack.run_scenario("new", OWNER, steps(*lines), REPORT)
        self.assertEqual([s["error"] for s in snaps], [None] * len(snaps))
        return {s["name"]: [
            (int(t), extruder, float(e)) for t, extruder, e in re.findall(
                r"HOOK T(\d) (\w+) E(\S+)", "\n".join(s["responses"]))]
            for s in snaps[1:]}

    def assert_toolheads(self, calls, expected):
        for toolhead, extruder, _ in calls:
            self.assertEqual(extruder, ("extruder", "extruder1")[toolhead])
        # A repeated call for the same toolhead does no harm
        toolheads = [c[0] for c in calls]
        self.assertEqual([t for i, t in enumerate(toolheads)
                          if i == 0 or t != toolheads[i - 1]], expected)

    def test_tool_changes(self):
        hooks = self.hooks("G28", "T1", "T0")
        self.assert_toolheads(hooks["T1"], [1])
        self.assert_toolheads(hooks["T0"], [0])

    def test_before_the_purge_of_the_new_toolhead(self):
        snaps = stack.run_scenario("new", OWNER, steps("G28", "T1"), REPORT)
        calls = re.findall(r"HOOK T1 extruder1 E(\S+)",
                           "\n".join(snaps[2]["responses"]))
        self.assertEqual(float(calls[0]), 0.)

    def test_filament_change_of_the_other_toolhead(self):
        hooks = self.hooks("G28", "LOAD_FILAMENT TOOLHEAD=1",
                           "UNLOAD_FILAMENT TOOLHEAD=1")
        self.assert_toolheads(hooks["LOAD_FILAMENT TOOLHEAD=1"], [1, 0])
        self.assert_toolheads(hooks["UNLOAD_FILAMENT TOOLHEAD=1"], [1, 0])

    def test_copy_and_mirror_mode(self):
        hooks = self.hooks("G28", "T1", "IDEX_COPY", "IDEX_SINGLE", "T1",
                           "IDEX_MIRROR")
        self.assert_toolheads(hooks["IDEX_COPY"], [0])
        self.assert_toolheads(hooks["IDEX_MIRROR"], [0])

    def test_remapped_toolheads(self):
        # RatOS swaps the toolheads only for the g-code of a print
        hooks = self.hooks(
            "G28", "REMAP_TOOLHEADS TOOLHEADS=1,0", "SET_GCODE_VARIABLE "
            "MACRO=START_PRINT VARIABLE=is_printing_gcode VALUE=True", "T0")
        self.assert_toolheads(hooks["T0"], [1])

    def test_example_of_the_guide(self):
        snaps = stack.run_scenario("new", OWNER, steps("G28", "T1"),
                                   COLD_EXTRUSION + usage_macros()[1])
        self.assertIsNone(snaps[2]["error"])
        self.assertIn("Toolhead 1 is active", "\n".join(snaps[2]["responses"]))

    def test_wrong_extruder_is_still_an_error(self):
        snaps = stack.run_scenario("new", OWNER, steps(
            "ACTIVATE_EXTRUDER EXTRUDER=extruder7", "ACTIVATE_EXTRUDER"),
            REPORT)
        for snap in snaps[1:]:
            self.assertTrue(snap["error"], snap["name"])
            self.assertNotIn("HOOK", "\n".join(snap["responses"]))


class SpoolmanMacrosTest(unittest.TestCase):
    def active_spools(self, *lines, saved=""):
        """The active spool that Moonraker was told in each step."""
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / OWNER
            shutil.copytree(stack.CONFIGS / OWNER, config)
            with open(config / "ratos-variables.cfg", "a") as f:
                f.write(saved)
            snaps = stack.run_scenario(
                "new", config, steps(*lines), COLD_EXTRUSION
                + "[remotecalls]\n" + usage_macros()[0])
        self.assertEqual([s["error"] for s in snaps], [None] * len(snaps))
        result = {}
        for snap in snaps[1:]:
            calls = re.findall(
                r'REMOTE spoolman_set_active_spool {"spool_id": (\w+)}',
                "\n".join(snap["responses"]))
            result[snap["name"]] = calls[-1] if calls else None
        return result

    def test_each_toolhead_has_its_spool(self):
        choose = "SET_GCODE_VARIABLE MACRO=T%d VARIABLE=spool_id VALUE=%d"
        spools = self.active_spools(
            choose % (0, 11), choose % (1, 22), "G28", "T1", "T0", "IDEX_COPY")
        self.assertEqual((spools["T1"], spools["T0"], spools["IDEX_COPY"]),
                         ("22", "11", "11"))

    def test_no_spool_chosen(self):
        spools = self.active_spools(
            "SET_GCODE_VARIABLE MACRO=T0 VARIABLE=spool_id VALUE=11",
            "G28", "T1", "T0")
        self.assertEqual((spools["T1"], spools["T0"]), ("null", "11"))

    def test_spools_are_restored_after_a_restart(self):
        spools = self.active_spools("G28", "T1", "T0",
                                    saved="t0__spool_id = 11\n"
                                          "t1__spool_id = 22\n")
        self.assertEqual((spools["T1"], spools["T0"]), ("22", "11"))

    def test_start_of_a_print_with_the_toolhead_that_is_active(self):
        # START_PRINT does not activate the extruder then. Moonraker may have
        # missed the call after Klipper's start: it was not connected yet.
        start = [step["gcode"].replace("USED_TOOLS=0,1", "USED_TOOLS=0")
                 .replace("TOTAL_TOOLSHIFTS=2", "TOTAL_TOOLSHIFTS=0")
                 .replace("220,220", "220").replace("215,215", "215")
                 for step in scenarios.printing(OWNER)
                 if step["name"].startswith((
                     "SET_GCODE", "BEACON", "BED_MESH_CLEAR", "START_PRINT"))]
        spools = self.active_spools(*start, saved="t0__spool_id = 11\n")
        self.assertEqual(spools[start[-1]], "11")


if __name__ == "__main__":
    unittest.main()
