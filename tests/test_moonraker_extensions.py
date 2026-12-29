"""RatOS's own check that its Moonraker components are registered.

Runs verify_registered_extensions from ratos-common.sh, which every update of
RatOS calls, with a stand-in for the "ratos" command that keeps a list.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

import stack

SCRIPTS = stack.BUILD / "new" / "configurator" / "configuration" / "scripts"
RATOS = r"""
ratos() {
	case "$2 $3" in
		"list --non-interactive")
			echo "9 Registered Klipper Extensions:"
			cat "$HOME/klipper"
			echo "9 Registered Moonraker Extensions:"
			cat "$HOME/moonraker" ;;
		"register klipper") [ "$4" = -k ] && shift; echo "$4 -> $5" >> "$HOME/klipper" ;;
		"register moonraker") echo "$4 -> $5" >> "$HOME/moonraker" ;;
	esac
}
getent() { echo "pi:x:1:1::$HOME:"; }
report_status() { :; }
"""


class MoonrakerExtensionsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        config = self.home / "printer_data" / "config"
        config.mkdir(parents=True)
        (config / "RatOS").symlink_to(SCRIPTS.parent)
        timelapse = self.home / "moonraker-timelapse" / "component"
        timelapse.mkdir(parents=True)
        (timelapse / "timelapse.py").touch()
        self.expected = {
            "spoolman_idex": str((SCRIPTS.parent / "moonraker"
                                  / "spoolman_idex.py").resolve()),
            "timelapse": str(timelapse / "timelapse.py")}

    def registered(self, moonraker=""):
        """The Moonraker components after RatOS's check."""
        (self.home / "klipper").touch()
        (self.home / "moonraker").write_text(moonraker)
        function = subprocess.run(
            ["sed", "-n", "/^verify_registered_extensions()/,/^}/p",
             str(SCRIPTS / "ratos-common.sh")],
            check=True, stdout=subprocess.PIPE, text=True).stdout
        subprocess.run(
            ["bash", "-c", RATOS + function + "verify_registered_extensions"],
            check=True, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env={
                "PATH": "/usr/bin:/bin", "HOME": str(self.home),
                "RATOS_USERNAME": "pi", "BEACON_DIR": str(self.home),
                "RATOS_PRINTER_DATA_DIR": str(self.home / "printer_data")})
        lines = (self.home / "moonraker").read_text().splitlines()
        return dict(line.split(" -> ") for line in lines)

    def test_missing_components_are_registered(self):
        self.assertEqual(self.registered(), self.expected)
        self.assertTrue(Path(self.expected["spoolman_idex"]).is_file())

    def test_registered_components_stay(self):
        before = "".join("%s -> %s\n" % item for item in self.expected.items())
        self.assertEqual(self.registered(before), self.expected)


if __name__ == "__main__":
    unittest.main()
