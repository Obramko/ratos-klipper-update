"""The phase correction plugin on the ported stack.

What this cannot show is whether the correction is right for real motors: that
takes an accelerometer and the printer.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import stack
from test_idex import OWNER, modes, steps

PLUGIN = stack.ROOT / "upstream" / "klipper-phase-correction"
PATCHES = stack.ROOT / "phase-correction"
sys.path.append(str(PLUGIN / "tests"))
import steps as stepstream  # noqa: E402  (the plugin's own decoder)

IDEX_MOTORS = ("stepper_x", "dual_carriage", "stepper_y", "stepper_y1")
MAIN_DICT = stack.BUILD / "dict" / "new" / "btt-octopus-11.dict"
SAFE_DISTANCE = 55.


def link_plugin(source):
    link = stack.BUILD / "new/klipper/klippy/extras/phase_correction"
    if link.is_symlink():
        link.unlink()
    link.symlink_to(source / "phase_correction")


def section(motors, *extra):
    return "\n".join((
        "[phase_correction]", "steppers: " + ", ".join(motors),
        "auto_enable: False", "results_dir: /tmp",
        "profile: /tmp/phase-correction-none.json", "accel_chip: beacon",
        *extra))


PROBE = section(IDEX_MOTORS) + "\n[pcprobe]\n"


def found(snapshot):
    for line in snapshot["responses"]:
        if line.startswith("PC_FOUND "):
            return json.loads(line[len("PC_FOUND "):])
    return None


class PhaseCorrectionTest(unittest.TestCase):
    maxDiff = 3000

    def setUp(self):
        link_plugin(PLUGIN)

    def check_modes(self, result, t1_first=False):
        self.assertEqual(
            {name: entry["mode"] for name, entry in result.items()}, {
                "stepper_x": "x PRIMARY",
                "dual_carriage": "dual_carriage PRIMARY",
                "stepper_y": "x PRIMARY + dual_carriage MIRROR"})
        # Only the measured motors may turn. x = left carriage.
        self.assertEqual([round(v, 6) for v in result["stepper_y"][
            "direction"]], [-1., 1., 0.])
        for entry in result.values():
            place = entry["carriages"]
            self.assertGreaterEqual(place["dual_carriage"] - place["x"],
                                    SAFE_DISTANCE)
            for name, target in entry["targets"].items():
                self.assertAlmostEqual(place[name], target, 3)

    def test_plugin_loads(self):
        for config, motors in (("v-core-4-300", ("stepper_x", "stepper_y")),
                               ("v-core-4-hybrid-300",
                                ("stepper_x", "stepper_y")),
                               (OWNER, IDEX_MOTORS)):
            with self.subTest(config):
                snapshots, log = stack.run(
                    "new", config, steps("G28", "PHASE_CORRECTION_STATUS"),
                    section(motors))
                self.assertIsNone(snapshots[-1]["error"])
                status = "\n".join(snapshots[-1]["responses"])
                self.assertIn("phase correction 0.", status)
                for motor in motors:
                    self.assertIn(motor, status)
                self.assertNotIn("unsupported firmware", status + log)
                self.assertNotIn("Traceback", log)

    def test_config_from_the_upgrade_guide_loads(self):
        text = (stack.ROOT / "UPGRADE.md").read_text()
        config, = re.findall(r"^```ini\n(.*?)^```$", text, re.M | re.S)
        snapshots, _ = stack.run("new", OWNER, steps(
            "G28", "T0", "PHASE_CORRECTION_STATUS"), config)
        self.assertEqual([s["error"] for s in snapshots],
                         [None] * len(snapshots))

    def test_mode_found_for_each_motor_group_t0_active(self):
        new = stack.run_scenario("new", OWNER, steps(
            "G28", "G1 X100 F6000", "PC_FIND_MODES"), PROBE)
        self.assertIsNone(new[-1]["error"])
        self.check_modes(found(new[-1]))
        # Both carriages are back where they were
        self.assertEqual(modes(new[-1]), ("PRIMARY", "INACTIVE"))
        self.assertAlmostEqual(new[-1]["position"][0], 100., 5)

    def test_t1_active_behaviour(self):
        scenario = steps("G28", "SET_DUAL_CARRIAGE CARRIAGE=1",
                         "G1 X450 F6000", "PC_FIND_MODES")
        new = stack.run_scenario("new", OWNER, scenario, PROBE)
        self.assertEqual(new[-1]["error"],
                         "Mode=MIRROR is not supported for carriage=0")
        # It stops before anything moves
        self.assertEqual(modes(new[-1]), ("INACTIVE", "PRIMARY"))
        self.assertEqual(new[-1]["steppers"]["dual_carriage"]["travel"], 0)

        with tempfile.TemporaryDirectory(dir=stack.BUILD) as tmp:
            patched = Path(tmp) / "plugin"
            subprocess.run(["cp", "-r", PLUGIN, patched], check=True)
            for patch in sorted(PATCHES.glob("*.patch")):
                subprocess.run(["patch", "-s", "-p1", "-i", patch],
                               cwd=patched, check=True)
            link_plugin(patched)
            try:
                new = stack.run_scenario("new", OWNER, scenario, PROBE)
            finally:
                link_plugin(PLUGIN)
        self.assertIsNone(new[-1]["error"])
        self.check_modes(found(new[-1]))
        self.assertEqual(modes(new[-1]), ("INACTIVE", "PRIMARY"))
        self.assertAlmostEqual(new[-1]["position"][0], 450., 5)

    def test_correction_shifts_step_times_only(self):
        """In every carriage mode: other step times, same steps."""
        def run(mode, magnitude):
            scenario = steps(
                "SET_DUAL_CARRIAGE CARRIAGE=1",
                "SET_KINEMATIC_POSITION X=450 Y=250 Z=20",
                "SET_DUAL_CARRIAGE CARRIAGE=0",
                "SET_KINEMATIC_POSITION X=100 Y=250 Z=20", "G90",
                *("PHASE_CORRECTION_TABLE STEPPER=%s DIR=BOTH H=2"
                  " SPEEDS=20,200 MAGS=%s,%s PHAS=0,1" % (
                      motor, magnitude, magnitude) for motor in IDEX_MOTORS),
                *("PHASE_CORRECTION_REF STEPPER=%s MSCNT=200" % motor
                  for motor in IDEX_MOTORS),
                "PHASE_CORRECTION_ENABLE FORCE=1",
                "SET_DUAL_CARRIAGE " + mode,
                "G91", "G1 X30 F6000", "G1 Y-50", "G1 X-40 Y20", "M400")
            with tempfile.TemporaryDirectory(dir=stack.BUILD / "run") as tmp:
                snapshots, _ = stack.run(
                    "new", OWNER, scenario, section(
                        IDEX_MOTORS, "debug: True", "fade_start: 0",
                        "fade_end: 0"), keep=tmp)
                dump = subprocess.run(
                    [sys.executable,
                     stack.BUILD / "new/klipper/klippy/parsedump.py",
                     MAIN_DICT, Path(tmp) / "out"],
                    capture_output=True, text=True, check=True).stdout
            self.assertEqual([s["error"] for s in snapshots if s["error"]],
                             [])
            return snapshots[-1], stepstream.steps(dump)

        ticks = stepstream.clock_freq(MAIN_DICT) / 1e6
        for mode in ("CARRIAGE=0", "CARRIAGE=1", "CARRIAGE=1 MODE=COPY",
                     "CARRIAGE=1 MODE=MIRROR"):
            with self.subTest(mode):
                (on, with_shift), (zero, without) = (run(mode, .02),
                                                     run(mode, 0))
                self.assertEqual(on["position"], zero["position"])
                self.assertEqual(len(without), len(IDEX_MOTORS))
                self.assertEqual(set(with_shift), set(without))
                for pin, plain in without.items():
                    shifted = with_shift[pin]
                    self.assertEqual([d for _, d in shifted],
                                     [d for _, d in plain], pin)
                    self.assertGreater(max(
                        abs(a - b) for (a, _), (b, _) in zip(shifted, plain)
                    ) / ticks, 20., pin)


if __name__ == "__main__":
    unittest.main()
