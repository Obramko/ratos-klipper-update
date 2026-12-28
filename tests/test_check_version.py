"""The configurator's board version check (src/scripts/check-version.py)
against real firmware.

Klipper's firmware for Linux opens a pseudo terminal, so the script talks to
it like to a board on USB. Both Klipper versions check a board with either
firmware: after an upgrade the hardware page has to read a board that still
runs the old one. Everything runs in the Debian 11 container.

CHECK_VERSION_STOCK=1 tests RatOS's own script, which must fail with the new
Klipper.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = "src/scripts/check-version.py"
# From boardVersion in the configurator's src/server/routers/mcu.ts
VERSION = re.compile(r"Version:\s(v\d+\.\d+\.\d+-\d+-\w+)")
HOSTS = FIRMWARES = ("old", "new")
STATES = ("idle", "configured")


# ---- Inside the container -------------------------------------------------

# Leave the board as a stopped Klipper leaves it: configured
CONFIGURE = """
import sys
sys.path.insert(0, sys.argv[1] + '/klippy')
import reactor, serialhdl
r = reactor.Reactor()
s = serialhdl.SerialReader(r)
def run(eventtime):
    s.connect_uart(sys.argv[2], 250000)
    s.send('allocate_oids count=0')
    s.send('finalize_config crc=1')
    print(s.send_with_response('get_config', 'config')['is_config'])
    s.disconnect()
    r.end()
r.register_callback(run)
r.run()
"""

# Boards have a "reset" command, the firmware for Linux does not. Restart the
# process, which also replaces the device like a board reconnecting to USB.
RESET = """
void
command_reset(uint32_t *args)
{
    execv(orig_argv[0], orig_argv);
}
DECL_COMMAND_FLAGS(command_reset, HF_IN_SHUTDOWN, "reset");
"""


def sh(*args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, **kwargs)


def prepare(version, source, commit):
    """A Klipper checkout with its firmware for Linux and its C helper."""
    tree = "/tmp/klipper-" + version
    sh("git", "clone", "-q", "--shared", "--no-checkout", source, tree)
    sh("git", "-C", tree, "checkout", "-q", "--detach", commit)
    Path(tree, ".config").write_text("CONFIG_MACH_LINUX=y\n")
    with open(tree + "/src/linux/main.c", "a") as f:
        f.write(RESET)
    sh("make", "olddefconfig", cwd=tree)
    sh("make", "-j4", cwd=tree)
    sh(sys.executable, "-c", "import chelper; chelper.get_ffi()",
       cwd=tree + "/klippy")


def check(host, firmware, state, script):
    # The script follows a board over its restart by this kind of name
    name = "board-%s-%s-%s" % (host, firmware, state)
    device = "/dev/serial/by-path/" + name
    board = subprocess.Popen(
        ["/tmp/klipper-%s/out/klipper.elf" % firmware, "-I", device])
    try:
        while not os.path.exists(device):
            time.sleep(.05)
        if state == "configured":
            sh(sys.executable, "-c", CONFIGURE, "/tmp/klipper-" + firmware,
               device)
        # The configurator passes nothing else to the script
        run = subprocess.run(
            [sys.executable, script, device], timeout=100, text=True,
            env={"KLIPPER_DIR": "/tmp/klipper-" + host,
                 "NODE_ENV": "production"},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return {"code": run.returncode, "output": run.stdout}
    except subprocess.TimeoutExpired as e:
        return {"code": "timeout", "output": str(e.stdout)}
    except subprocess.CalledProcessError as e:
        return {"code": "setup", "output": e.stdout}
    finally:
        board.kill()
        board.wait()


def inside(script, *trees):
    os.mkdir("/dev/serial/by-path")
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda t: prepare(*t.split("=")), trees))
        jobs = {(h, f, s): pool.submit(check, h, f, s, script)
                for h in HOSTS for f in FIRMWARES for s in STATES}
        result = {"-".join(k): job.result() for k, job in jobs.items()}
    for version in FIRMWARES:
        result["describe-" + version] = sh(
            "git", "-C", "/tmp/klipper-" + version, "describe", "--always",
            "--tags", "--long").stdout.strip()
    print(json.dumps(result))


# ---- On this machine ------------------------------------------------------

def fork_conf():
    lines = (ROOT / "fork.conf").read_text().splitlines()
    return dict(l.split("=", 1) for l in lines if l and not l.startswith("#"))


def patched_script(directory):
    """RatOS's script with this repository's patches."""
    target = Path(directory, SCRIPT)
    target.parent.mkdir(parents=True)
    target.write_bytes(subprocess.check_output(
        ["git", "-C", ROOT / "upstream/ratos-configurator", "show",
         fork_conf()["CONFIGURATOR_SOURCE_COMMIT"] + ":" + SCRIPT]))
    if not os.environ.get("CHECK_VERSION_STOCK"):
        for patch in sorted((ROOT / "configurator/patches").glob("*.patch")):
            if "+++ b/" + SCRIPT in patch.read_text():
                subprocess.run(["git", "apply", "--include=" + SCRIPT, patch],
                               cwd=directory, check=True)
    return target


class CheckVersionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image = subprocess.check_output(
            ["bash", "-c", "source scripts/lib.sh; ratos_image"],
            cwd=ROOT, text=True).strip()
        directory = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, directory)
        script = patched_script(directory)
        conf = fork_conf()
        run = subprocess.run(
            ["docker", "run", "--rm", "--network", "none",
             "--user", "%d:%d" % (os.getuid(), os.getgid()),
             "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1",
             "-v", "%s:%s:ro" % (ROOT, ROOT), "-v", directory + ":/script:ro",
             "--tmpfs", "/dev/serial:mode=1777",
             image, ROOT / ".venv/bin/python", Path(__file__).resolve(),
             "--inside", "/script/" + SCRIPT,
             "old=%s=%s" % (ROOT / "upstream/klipper",
                            conf["RATOS_KLIPPER_COMMIT"]),
             "new=%s=HEAD" % (ROOT / "build/new/klipper")],
            text=True, stdout=subprocess.PIPE)
        if run.returncode:
            raise RuntimeError("container failed: " + run.stdout)
        cls.results = json.loads(run.stdout.splitlines()[-1])

    def test_reports_the_version_of_the_firmware(self):
        for host in HOSTS:
            for firmware in FIRMWARES:
                for state in STATES:
                    with self.subTest(klipper=host, firmware=firmware,
                                      board=state):
                        r = self.results["-".join((host, firmware, state))]
                        self.assertEqual(r["code"], 0, r["output"])
                        self.assertIn("Version Check Complete", r["output"])
                        found = VERSION.search(r["output"])
                        self.assertIsNotNone(found, r["output"])
                        self.assertEqual(found.group(1),
                                         self.results["describe-" + firmware])

    def test_restarts_a_configured_board_first(self):
        for host in HOSTS:
            for firmware in FIRMWARES:
                with self.subTest(klipper=host, firmware=firmware):
                    key = "-".join((host, firmware, "configured"))
                    self.assertIn("MCU needs restart: is_config=1",
                                  self.results[key]["output"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        inside(*sys.argv[2:])
    else:
        unittest.main()
