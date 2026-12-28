"""Realtime Analysis must know the same input shapers as Klipper.

The web app has its own copy of Klipper's formulas (shapers.ts). It is run in
Node over a range of frequencies and damping ratios and compared with
klippy/extras/shaper_defs.py of the pinned Klipper release.

The sources tested are RatOS's with configurator/web-patches on top. Set
WITHOUT_PATCHES=1 to see the test fail on RatOS's own version.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "build/configurator-src"
FILE = "src/app/analysis/_worker/shapers.ts"


def git_show(clone, spec):
    return subprocess.run(["git", "-C", str(ROOT / "upstream" / clone), "show", spec],
                          check=True, capture_output=True, text=True).stdout


def conf(key):
    for line in (ROOT / "fork.conf").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1]
    raise KeyError(key)


def klipper_shapers(directory):
    for name in ("shaper_defs", "mathutil"):
        path = "klippy/%s%s.py" % ("extras/" if name == "shaper_defs" else "", name)
        (Path(directory) / (name + ".py")).write_text(
            git_show("klipper", "%s:%s" % (conf("KLIPPER_COMMIT"), path)))
    sys.path.insert(0, directory)
    try:
        # mathutil needs these only for functions that are not used here
        for name in ("chelper", "queuelogger"):
            sys.modules.setdefault(name, type(sys)(name))
        import shaper_defs
    finally:
        sys.path.remove(directory)
    return shaper_defs.INPUT_SHAPERS


def web_shapers(directory, points):
    subprocess.run([str(ROOT / "scripts/export-configurator-src.sh"),
                    conf("CONFIGURATOR_SOURCE_COMMIT"), str(SOURCES)], check=True)
    patched = Path(directory) / FILE
    patched.parent.mkdir(parents=True)
    patched.write_text(git_show("ratos-configurator", "%s:%s" % (
        conf("CONFIGURATOR_SOURCE_COMMIT"), FILE)))
    if not os.environ.get("WITHOUT_PATCHES"):
        for patch in sorted((ROOT / "configurator/web-patches").glob("*.patch")):
            subprocess.run(["git", "apply", "--include=" + FILE, str(patch)],
                           cwd=directory, check=True)
    result = subprocess.run(
        ["docker", "run", "--rm", "-i", "--network", "none",
         "--user", "%d:%d" % (os.getuid(), os.getgid()), "-e", "HOME=/tmp",
         "-v", "%s:/work:ro" % SOURCES,
         "-v", "%s:/work/%s:ro" % (patched, FILE),
         "-v", "%s:/test/shapers.ts:ro" % (ROOT / "tests/web/shapers.ts"),
         "-w", "/work/src", conf("CONFIGURATOR_NODE_IMAGE"),
         "node_modules/.bin/tsx", "--tsconfig", "tsconfig.json", "/test/shapers.ts"],
        input=json.dumps(points), capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout.splitlines()[-1])


class TestShapers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, directory)
        cls.klipper = klipper_shapers(directory)
        cls.points = [
            (shaper.name, freq, damping)
            for shaper in cls.klipper
            for freq in (shaper.min_freq, 35.5, 48.4, 60., 100., 150.)
            for damping in (0., 0.02, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3)
            if damping <= shaper.max_damping_ratio]
        cls.web = web_shapers(directory, cls.points)

    def test_same_shapers_and_lowest_frequencies(self):
        self.assertEqual([[s.name, s.min_freq] for s in self.klipper],
                         self.web["shapers"])

    def test_same_pulses(self):
        klipper = {s.name: s.init_func for s in self.klipper}
        for (name, freq, damping), (a, t) in zip(self.points, self.web["values"]):
            with self.subTest(shaper=name, freq=freq, damping=damping):
                want_a, want_t = klipper[name](freq, damping)
                self.assertEqual((len(want_a), len(want_t)), (len(a), len(t)))
                # Only the ratios of the pulses count, both programs divide
                # by their sum
                for want, got in zip(want_a, a):
                    self.assertAlmostEqual(want / sum(want_a), got / sum(a), delta=1e-9)
                for want, got in zip(want_t, t):
                    self.assertAlmostEqual(want, got, delta=1e-12)


if __name__ == "__main__":
    unittest.main()
