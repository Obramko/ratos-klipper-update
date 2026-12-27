"""Rat Rig's commissioning guide from the first start to the first prints.

Both stacks work through it from the same configuration, each with its own
files: what one session saves is what the next one starts with.
"""
import re
import shutil
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor

import commissioning
import stack
from compare import _equal_text, compare, load_accepted
from test_idex import OWNER

WORK = stack.BUILD / "commissioning"
PRINTERS = [OWNER, "v-core-4-idex-500", "v-core-4-1-idex-500"]
# One toolhead: other macros and scripts for the resonance measurements
SINGLE = "v-core-4-hybrid-500"
# These sessions end where a resonance test has stopped, see accepted.json
RESONANCES = ("belts", "input shaper")
SAVED = ("printer.cfg", "ratos-variables.cfg",
         "ratos_generated/dc-endstop.cfg", "ratos_generated/adjust-y-max.cfg")


def _add(config, text):
    """Add a block to printer.cfg, above the part SAVE_CONFIG manages."""
    path = config / "printer.cfg"
    head, mark, saved = path.read_text().partition("#*# <----")
    path.write_text(head + text + "\n" + mark + saved)


def _collect(kept, target):
    """The configuration a session leaves behind, ready for the next one."""
    shutil.copytree(kept / "printer_data" / "config", target,
                    ignore=shutil.ignore_patterns("RatOS", "printer-2*"))
    path = target / "printer.cfg"
    path.write_text(re.sub(
        r"\A\[difftest\]\n(\w+: .*\n)+\n*|^\[difftest\]\ncoil: .*\n", "",
        path.read_text(), flags=re.M))
    path = target / "RatOS.cfg"
    path.write_text(re.sub(r"/\S+/printer_data", "/home/pi/printer_data",
                           path.read_text()))


def commission(which, config, sessions=commissioning.sessions):
    """Return {session: snapshots} and {session: {file: text}}."""
    size = int(re.search(r"\d00", config).group()) if config != OWNER else 500
    work = WORK / config / which
    shutil.rmtree(work, ignore_errors=True)
    source = work / "start"
    shutil.copytree(stack.CONFIGS / config, source)
    snapshots, files = {}, {}
    for index, (name, addition, commands) in enumerate(sessions(size)):
        _add(source, addition)
        kept = work / ("run%d" % index)
        snapshots[name] = stack.run(
            which, source, commissioning.steps(commands), keep=kept,
            sensors=True, coil=work / "coil.npy")[0]
        source = work / ("config%d" % index)
        _collect(kept, source)
        files[name] = {f: (source / f).read_text() for f in SAVED
                       if (source / f).exists()}
        for path in (kept / "resonances").iterdir():
            with open(work / path.name, "a") as f:
                f.write(path.read_text())
    return snapshots, files


def _single_toolhead(size):
    return [("belts", "", ["G28", "MEASURE_COREXY_BELT_TENSION"]),
            ("input shaper", "", ["G28", "GENERATE_SHAPER_GRAPHS"])]


def _without_pid(text):
    return re.sub(r"(?m)^#\*# pid_k\w = .*$", "", text)


class CommissioningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runs = [(which, config) for config in PRINTERS + [SINGLE]
                for which in ("old", "new")]
        with ThreadPoolExecutor(len(runs)) as pool:
            cls.result = dict(zip(runs, pool.map(
                lambda run: commission(*run, *(
                    [_single_toolhead] if run[1] == SINGLE else [])), runs)))

    def sessions(self):
        return [(config, name) for config in PRINTERS + [SINGLE]
                for name in self.result["old", config][0]]

    def test_every_step_does_the_same(self):
        for config, name in self.sessions():
            with self.subTest(printer=config, session=name):
                old, new = [self.result[which, config][0][name]
                            for which in ("old", "new")]
                kind = "resonances" if name in RESONANCES else "commissioning"
                self.assertEqual(compare(
                    old, new, accepted=load_accepted(), probed=True,
                    config="%s %s" % (kind, config)), [])

    def test_the_guide_works_without_errors(self):
        for config, name in self.sessions():
            with self.subTest(printer=config, session=name):
                self.assertEqual(
                    [(s["name"], s["error"])
                     for s in self.result["new", config][0][name]
                     if s["error"]], [])

    def test_saved_files_agree(self):
        for config, name in self.sessions():
            with self.subTest(printer=config, session=name):
                old, new = [self.result[which, config][1][name]
                            for which in ("old", "new")]
                self.assertEqual(set(old), set(new))
                for file in old:
                    a, b = _without_pid(old[file]), _without_pid(new[file])
                    if not _equal_text(a, b, probed=True):
                        self.assertEqual(a, b)

    def test_calibration_reaches_the_configuration(self):
        for config in PRINTERS:
            files = self.result["new", config][1]
            start, end = files["x direction"], files["prints"]
            self.assertIn("[skew_correction my_skew]", end["printer.cfg"])
            self.assertIn("pid_kp", end["printer.cfg"])
            for name in ("ratos-variables.cfg",
                         "ratos_generated/dc-endstop.cfg"):
                self.assertNotEqual(start.get(name), end[name])

    def test_graph_scripts_recommend_the_same(self):
        for config, count in [(c, 12) for c in PRINTERS] + [(SINGLE, 2)]:
            with self.subTest(printer=config):
                subprocess.run([str(stack.ROOT / "tests/run_graphs.sh"),
                                str(WORK / config)], check=True)
                old, new = [re.findall(
                    r"Recommended shaper\w* is (\w+) @ ([\d.]+) Hz",
                    (WORK / config / which / "graphs.log").read_text())
                    for which in ("old", "new")]
                self.assertEqual(len(old), count)
                self.assertEqual([s for s, _ in old], [s for s, _ in new])
                # Klipper v0.14.0 reworked how it rates the shapers
                for (_, a), (_, b) in zip(old, new):
                    self.assertAlmostEqual(float(a), float(b), delta=.5)


if __name__ == "__main__":
    unittest.main()
