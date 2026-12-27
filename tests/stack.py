"""Run g-code scenarios on the original ("old") or the ported ("new") stack."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CONFIGS = ROOT / "tests" / "config"
EXTRAS = ROOT / "tests" / "klippy_extras"
PYTHON = ROOT / ".venv" / "bin" / "python"

IDEX = [c.name for c in sorted(CONFIGS.iterdir()) if "idex" in c.name]
ALL_CONFIGS = [c.name for c in sorted(CONFIGS.iterdir()) if c.is_dir()]


class KlippyFailed(Exception):
    """Klippy did not run the scenario; the message holds the log tail."""


def _dictionaries(stack, workdir):
    text = (workdir / "RatOS.cfg").read_text()
    dicts = BUILD / "dict" / stack
    args = []
    for section, board in re.findall(
            r"^\[mcu ?([^\]]*)\]\s*\nserial: /dev/RatOS/(\S+)", text, re.M):
        path = dicts / (re.sub(r"-t\d$", "", board) + ".dict")
        args += ["-d", "%s=%s" % (section, path) if section else str(path)]
    args += ["-d", "rpi=%s" % (dicts / "host.dict"),
             "-d", "beacon=%s" % (dicts / "beacon.dict")]
    return args


def run(stack, config, steps, extra_config="", keep=None, sensors=False,
        coil=None):
    """Return (snapshots, log text). See run_scenario for the arguments."""
    base = BUILD / "run"
    base.mkdir(parents=True, exist_ok=True)
    source = CONFIGS / config if isinstance(config, str) else Path(config)
    tree = BUILD / stack
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        tmp = Path(tmp)
        workdir = tmp / "printer_data" / "config"
        shutil.copytree(source, workdir)
        (workdir / "RatOS").symlink_to(tree / "configurator/configuration")
        (tmp / "printer_data" / "gcodes").mkdir()
        cfg = workdir / "RatOS.cfg"
        cfg.write_text(cfg.read_text().replace(
            "/home/pi/printer_data", str(tmp / "printer_data")))
        (tmp / "scenario.json").write_text(json.dumps(steps))
        (tmp / "test.gcode").write_text("DIFFTEST_RUN\n")
        printer_cfg = (workdir / "printer.cfg").read_text()
        head, mark, autosave = printer_cfg.partition("#*# <----")
        (workdir / "printer.cfg").write_text(
            "[difftest]\nscenario: %s\noutput: %s\nsensors: %s\n"
            "%s\n%s\n%s%s" % (
                tmp / "scenario.json", tmp / "result.json", sensors, head,
                "[difftest]\ncoil: %s\n%s" % (coil, extra_config)
                if coil else extra_config, mark, autosave))
        extras = tree / "klipper" / "klippy" / "extras"
        for module in EXTRAS.glob("*.py"):
            link = extras / module.name
            if not link.is_symlink():
                try:
                    link.symlink_to(module)
                except FileExistsError:
                    pass
        env = dict(os.environ, HOME=str(tmp), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONHASHSEED="0")
        log = tmp / "klippy.log"
        command = [str(PYTHON), str(ROOT / "tests" / "run_klippy.py"),
                   str(tree / "klipper"), str(workdir / "printer.cfg"),
                   "-i", str(tmp / "test.gcode"), "-o", str(tmp / "out"),
                   "-l", str(log)] + _dictionaries(stack, workdir)
        proc = subprocess.run(command, env=env, cwd=tmp, timeout=900,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        text = log.read_text(errors="replace") if log.exists() else ""
        if keep:
            shutil.copytree(tmp, keep, symlinks=True, dirs_exist_ok=True,
                            # The steps of a long run take gigabytes
                            ignore=sensors and shutil.ignore_patterns("out")
                            or None)
        result = tmp / "result.json"
        if not result.exists():
            # Skip the config dump at the top of the log
            tail = text.rpartition("=======================")[2]
            raise KlippyFailed("%s %s: klippy exit %s\n%s\n%s" % (
                stack, source.name, proc.returncode, proc.stdout[-2000:],
                tail[-6000:]))
        return json.loads(result.read_text()), text


def run_scenario(stack, config, steps, extra_config=""):
    """Run steps and return one machine snapshot per step, plus "startup".

    stack: "old" or "new"; config: a directory in tests/config, or its name;
    steps: [{"name": ..., "gcode": ...}, ...].
    """
    return run(stack, config, steps, extra_config)[0]


if __name__ == "__main__":
    # python tests/stack.py <old|new> <config> [g-code line ...]
    lines = [{"name": g, "gcode": g} for g in sys.argv[3:]]
    try:
        print(json.dumps(run_scenario(sys.argv[1], sys.argv[2], lines),
                         indent=1))
    except KlippyFailed as failure:
        sys.exit(str(failure))
