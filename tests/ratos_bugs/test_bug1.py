"""RatOS bug 1: reading the status of [ratos] while Klipper is connecting.

Runs RatOS's original stack with the branch fix/ratos-status-before-connect:
    cd tests && ../.venv/bin/python -m unittest ratos_bugs.test_bug1
"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stack

# Two runs of this file may share the stack
MODULE = "status_probe_%d" % os.getpid()
OWNER = "v-core-4-idex-owner"
BEFORE = {"name": "ratos", "last_processed_file_result": None,
          "last_check_bed_mesh_profile_exists_result": None,
          "safe_home_position": [None, None],
          "last_move_to_safe_z_home_position": None}

# Loaded into klippy as [status_probe_<pid>]. It acts at klippy:mcu_identify, when
# all objects exist and klippy:connect has not been sent yet. On a printer
# klippy talks to the boards there, and serves its API clients meanwhile.
PROBE = '''
import json


class Client:
    """An API connection that keeps what klippy sends."""
    def __init__(self, probe):
        self.probe = probe

    def is_closed(self):
        return False

    def send(self, data):
        self.probe.note("updates", data["params"]["status"])


class StatusProbe:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.output = config.get("output")
        self.notes = {}
        action = getattr(self, config.get("action"))
        self.printer.register_event_handler(config.get("event"), action)

    def note(self, key, value):
        # Klippy may be about to crash, so save every note at once
        self.notes.setdefault(key, []).append(value)
        with open(self.output, "w") as f:
            json.dump(self.notes, f)

    def call(self, name, *args):
        try:
            result = getattr(self.printer.lookup_object("ratos"), name)(*args)
        except Exception as e:
            result = "%s: %s" % (type(e).__name__, e)
        self.note(name, result)

    def status(self):
        self.call("get_status", self.reactor.monotonic())

    def strict(self):
        self.call("get_printable_max_dimensions")
        self.call("get_safe_home_position")
        self.note("state", self.printer.get_state_message()[0])

    def subscribe(self):
        self._connect_client({"ratos": None})

    def subscribe_like_fluidd(self):
        # onPrinterObjectsList in Fluidd's src/store/printer/actions.ts
        self._connect_client({
            name: None for name, obj in self.printer.lookup_objects()
            if hasattr(obj, "get_status") and name.split()[0] != "menu"})

    def _connect_client(self, objects):
        self.reactor.register_callback(lambda e: self._subscribe(objects))
        # Let the reactor serve the client, as waiting for a board does
        self.reactor.pause(self.reactor.monotonic() + .5)
        self.note("updates", "connected")

    def _subscribe(self, objects):
        import webhooks
        request = webhooks.WebRequest(Client(self), json.dumps({
            "id": 1, "method": "objects/subscribe",
            "params": {"objects": objects}}))
        self.printer.lookup_object("webhooks").get_callback(
            "objects/subscribe")(request)
        self.note("updates", request.finish()["result"]["status"])


def load_config(config):
    return StatusProbe(config)
'''


class StatusBeforeConnectTest(unittest.TestCase):
    maxDiff = 3000
    stack = "bug1"

    @classmethod
    def setUpClass(cls):
        module = (stack.BUILD / cls.stack / "klipper" / "klippy" / "extras"
                  / (MODULE + ".py"))
        module.write_text(PROBE)
        cls.addClassCleanup(module.unlink)

    def probe(self, action, event="klippy:mcu_identify"):
        """Return (notes, final snapshot or None, klippy's failure)."""
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "notes.json"
            snapshots, failure = [None], ""
            try:
                snapshots = stack.run_scenario(
                    self.stack, OWNER, [{"name": "status", "gcode": "M400",
                                         "status": ["ratos"]}],
                    "[%s]\naction: %s\nevent: %s\noutput: %s\n"
                    % (MODULE, action, event, output))
            except stack.KlippyFailed as e:
                failure = str(e)
            notes = json.loads(output.read_text()) if output.exists() else {}
            return notes, snapshots[-1], failure

    def test_status_before_connect(self):
        notes, last, failure = self.probe("status")
        self.assertEqual(notes["get_status"], [BEFORE])
        self.assertEqual(failure, "")
        self.assertEqual(last["status"]["ratos"]["safe_home_position"],
                         [250., 250.])

    def test_client_subscribes_while_connecting(self):
        # What Fluidd does. The error is raised in a timer: klippy stops.
        notes, last, failure = self.probe("subscribe")
        self.assertEqual(re.findall(r"^\w+Error: .*", failure, re.M), [])
        self.assertEqual(failure, "")
        self.assertEqual(notes["updates"], [
            {"ratos": BEFORE}, "connected",
            {"ratos": {"safe_home_position": [250., 250.]}}])

    def test_fluidd_connects_while_connecting(self):
        # Fluidd wants every object, and each of them can stop klippy
        notes, last, failure = self.probe("subscribe_like_fluidd")
        self.assertEqual(re.findall(r"^\w+Error: .*", failure, re.M), [])
        self.assertEqual(failure, "")
        updates = notes["updates"]
        self.assertEqual(updates[0]["ratos"], BEFORE)
        self.assertEqual(updates[1], "connected")
        seen = {}
        for update in updates[2:]:
            for name in ("ratos", "fastconfig", "configfile"):
                seen.setdefault(name, {}).update(update.get(name, {}))
        self.assertEqual(seen["ratos"]["safe_home_position"], [250., 250.])
        # fastconfig is a copy of configfile, complete once connected
        self.assertIn("gcode_macro ratos", seen["fastconfig"]["settings"])
        self.assertEqual(seen["fastconfig"]["config"],
                         updates[0]["configfile"]["config"])

    def test_other_callers_before_connect(self):
        # They need the real values, so they must not get None instead
        notes, last, failure = self.probe("strict")
        error = "AttributeError: 'NoneType' object has no attribute 'variables'"
        self.assertEqual(notes["get_printable_max_dimensions"], [error])
        self.assertEqual(notes["get_safe_home_position"], [error])

    def test_other_callers_before_the_area_is_calculated(self):
        # klippy:ready comes before the delayed g-code that calculates it
        notes, last, failure = self.probe("strict", "klippy:ready")
        self.assertIn("(CALCULATE_PRINTABLE_AREA)", notes["state"][0])

    def test_status_after_startup(self):
        for config, position in ((OWNER, [250., 250.]),
                                 ("v-core-4-300", [150., 150.])):
            with self.subTest(config=config):
                result = stack.run_scenario(self.stack, config, [
                    {"name": name, "gcode": name, "status": ["ratos"]}
                    for name in ("M400", "G28")])
                self.assertEqual(
                    [r["status"]["ratos"] for r in result[1:]],
                    [dict(BEFORE, safe_home_position=position),
                     dict(BEFORE, safe_home_position=position,
                          last_move_to_safe_z_home_position=position)])


if __name__ == "__main__":
    unittest.main()
