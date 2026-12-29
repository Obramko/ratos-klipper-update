"""Our Moonraker component that charges the second spool in COPY and MIRROR.

Runs the Moonraker that RatOS pins, with its own Spoolman component, against a
Klipper and a Spoolman that exist only as sockets. The states that Klipper
sends here are the ones RatOS's macros produce, see docs/spoolman.md.
Needs scripts/setup-moonraker.sh.
"""
import asyncio
import base64
import hashlib
import json
import re
import socket
import tempfile
import unittest
import urllib.request
from pathlib import Path

import stack

MOONRAKER = stack.BUILD / "moonraker"
PYTHON = stack.ROOT / ".venv-moonraker" / "bin" / "python"
COMPONENT = (stack.BUILD / "new" / "configurator" / "configuration"
             / "moonraker" / "spoolman_idex.py")
SINGLE = {"extruder": {"motion_queue": "extruder"},
          "extruder1": {"motion_queue": "extruder1"}}
COPY = {"extruder1": {"motion_queue": "extruder"}}
END_COPY = {"extruder1": {"motion_queue": "extruder1"}}


def spool(tool, spool_id):
    return {"gcode_macro T%d" % tool: {"spool_id": spool_id}}


class FakeKlipper:
    """Klipper's API socket: answers requests, sends the states of a test."""

    def __init__(self, **objects):
        self.objects = {"webhooks": {"state": "ready", "state_message": ""},
                        "toolhead": {"position": [0., 0., 0., 0.],
                                     "extruder": "extruder"}}
        self.update(SINGLE, objects)
        self.writer = None
        self.subscribed = set()

    def update(self, *states):
        for state in states:
            for name, fields in state.items():
                self.objects.setdefault(name, {}).update(fields)

    async def serve(self, reader, writer):
        self.writer = writer
        try:
            while True:
                request = json.loads((await reader.readuntil(b"\x03"))[:-1])
                self._write({"id": request["id"],
                             "result": self._answer(request)})
        except (asyncio.IncompleteReadError, ConnectionError):
            pass

    def _answer(self, request):
        method, params = request["method"], request.get("params", {})
        if method == "info":
            return {"state": "ready", "state_message": "", "klipper_path": "/k",
                    "python_path": "/p", "software_version": "test"}
        if method == "list_endpoints":
            return {"endpoints": []}
        if method == "objects/list":
            return {"objects": list(self.objects)}
        if method == "objects/subscribe":
            self.subscribed.update(params["objects"])
        if method in ("objects/query", "objects/subscribe"):
            return {"eventtime": 0., "status": {
                name: {field: value for field, value
                       in self.objects.get(name, {}).items()
                       if fields is None or field in fields}
                for name, fields in params["objects"].items()}}
        return {}

    def _write(self, message):
        self.writer.write(json.dumps(message).encode() + b"\x03")

    def send(self, *states):
        """One status update with everything in states."""
        self.update(*states)
        status = {}
        for state in states:
            for name, fields in state.items():
                status.setdefault(name, {}).update(fields)
        self._write({"method": "process_status_update",
                     "params": {"eventtime": 0., "status": status}})

    def extrude(self, position, *states):
        self.send({"toolhead": {"position": [0., 0., 0., position]}}, *states)

    def set_active_spool(self, spool_id):
        self._write({"method": "spoolman_set_active_spool",
                     "params": {"spool_id": spool_id}})


class FakeSpoolman:
    def __init__(self):
        self.used = {}

    async def serve(self, reader, writer):
        try:
            while True:
                head = (await reader.readuntil(b"\r\n\r\n")).decode()
                key = re.search(r"Sec-WebSocket-Key: (\S+)", head, re.I)
                if key:
                    await self._websocket(key[1], reader, writer)
                    return
                length = re.search(r"Content-Length: (\d+)", head, re.I)
                body = await reader.readexactly(int(length[1]) if length else 0)
                use = re.match(r"PUT /api/v1/spool/(\d+)/use ", head)
                if use:
                    spool_id = int(use[1])
                    self.used[spool_id] = (self.used.get(spool_id, 0.)
                                           + json.loads(body)["use_length"])
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n"
                             b"Content-Type: application/json\r\n\r\n{}")
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    async def _websocket(self, key, reader, writer):
        accept = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        writer.write(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket"
                     b"\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "
                     + accept + b"\r\n\r\n")
        while await reader.read(1024):
            pass


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class MoonrakerTest(unittest.IsolatedAsyncioTestCase):
    sections = ""

    async def start(self, sync_rate=3600, spoolman=True, **objects):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name)
        for folder in ("config", "logs", "comms"):
            (data / folder).mkdir()
        link = MOONRAKER / "moonraker" / "components" / "spoolman_idex.py"
        if not link.is_symlink():
            link.symlink_to(COMPONENT)

        self.klipper = FakeKlipper(**objects)
        servers = [await asyncio.start_unix_server(
            self.klipper.serve, data / "comms" / "klippy.sock")]
        self.spoolman = FakeSpoolman()
        spoolman_port, self.port = free_port(), free_port()
        servers.append(await asyncio.start_server(
            self.spoolman.serve, "127.0.0.1", spoolman_port))
        for server in servers:
            self.addCleanup(server.close)
        # No system services, and no announcements from the internet
        (data / "config" / "moonraker.conf").write_text(
            "[server]\nhost: 127.0.0.1\nport: %d\nklippy_uds_address: %s\n"
            "[machine]\nprovider: none\nvalidate_service: False\n"
            "[announcements]\ndev_mode: True\n"
            "[authorization]\ntrusted_clients: 127.0.0.1\n%s%s" % (
                self.port, data / "comms" / "klippy.sock",
                "[spoolman]\nserver: http://127.0.0.1:%d\nsync_rate: %d\n" % (
                    spoolman_port, sync_rate) if spoolman else "",
                self.sections))
        self.log = data / "logs" / "moonraker.log"
        process = await asyncio.create_subprocess_exec(
            str(PYTHON), str(MOONRAKER / "moonraker" / "moonraker.py"),
            "-d", str(data), stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL)

        async def stop():
            process.terminate()
            await process.wait()
        self.addAsyncCleanup(stop)
        if spoolman:
            await self.wait_for(lambda s: s["spoolman_connected"])
        # Moonraker says "ready" before its components have subscribed
        expected = {"webhooks"}
        if spoolman:
            expected.add("toolhead")
            if self.sections:
                expected.add("extruder1")
        for _ in range(200):
            info = await self.get("/server/info")
            if (info and info["klippy_state"] == "ready"
                    and expected <= self.klipper.subscribed):
                await asyncio.sleep(.2)
                return info
            await asyncio.sleep(.05)
        self.fail(self.log.read_text()[-3000:])

    async def get(self, path):
        def request():
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d%s" % (
                        self.port, path), timeout=5) as response:
                    return json.load(response)["result"]
            except OSError:
                return None
        return await asyncio.get_running_loop().run_in_executor(None, request)

    async def wait_for(self, condition):
        status = None
        for _ in range(200):
            status = await self.get("/server/spoolman/status")
            if status and condition(status):
                return status
            await asyncio.sleep(.05)
        self.fail("%s\n%s" % (status, self.log.read_text()[-3000:]))

    async def activate(self, spool_id):
        self.klipper.set_active_spool(spool_id)
        await self.wait_for(lambda s: s["spool_id"] == spool_id)

    async def assert_used(self, expected):
        """What each spool is charged once all updates have arrived."""
        used = lambda s: {r["spool_id"]: round(r["filament_used"], 6)
                          for r in s["pending_reports"]}
        for _ in range(60):
            status = await self.get("/server/spoolman/status")
            if used(status) == expected:
                break
            await asyncio.sleep(.05)
        # Nothing more may follow
        await asyncio.sleep(.2)
        self.assertEqual(used(await self.get("/server/spoolman/status")),
                         expected)

    async def start_with_spools(self, first=11, second=22, active=11, **kw):
        await self.start(**spool(0, first), **spool(1, second), **kw)
        if active:
            await self.activate(active)


class SpoolmanIdexTest(MoonrakerTest):
    sections = "[spoolman_idex]\n"

    async def test_copy_mode_charges_both_spools(self):
        await self.start_with_spools()
        self.klipper.send(COPY)
        self.klipper.extrude(15.)
        self.klipper.extrude(40.)
        await self.assert_used({11: 40., 22: 40.})

    async def test_single_mode_charges_the_active_spool_only(self):
        await self.start_with_spools()
        self.klipper.extrude(40.)
        await self.assert_used({11: 40.})

    async def test_retractions_are_not_charged(self):
        await self.start_with_spools()
        self.klipper.send(COPY)
        for position in (10., 8., 10., 12.):
            self.klipper.extrude(position)
        await self.assert_used({11: 12., 22: 12.})

    async def test_back_to_single_mode(self):
        await self.start_with_spools()
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        # The last bit of the copy arrives together with the change of mode
        self.klipper.extrude(12., END_COPY)
        self.klipper.extrude(20.)
        await self.assert_used({11: 20., 22: 12.})

    async def test_print_before_the_motors_are_linked(self):
        # RatOS links the motors for a moment in a tool change as well. What
        # was printed before that belongs to one spool.
        await self.start_with_spools()
        self.klipper.extrude(5., COPY)
        self.klipper.extrude(3.)
        self.klipper.extrude(5., END_COPY)
        await self.assert_used({11: 5.})

    async def test_other_toolhead_becomes_active(self):
        await self.start_with_spools()
        self.klipper.extrude(5.)
        await self.assert_used({11: 5.})
        await self.activate(22)
        self.klipper.extrude(100., {"toolhead": {"extruder": "extruder1"}})
        self.klipper.extrude(107.)
        await self.assert_used({11: 5., 22: 7.})
        await self.activate(11)
        self.klipper.extrude(5., {"toolhead": {"extruder": "extruder"}}, COPY)
        self.klipper.extrude(8.)
        await self.assert_used({11: 8., 22: 10.})

    async def test_spool_of_t1_is_the_active_one(self):
        # Fluidd makes a spool that is chosen for T1 in copy mode active
        await self.start_with_spools(active=22)
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        await self.assert_used({11: 10., 22: 10.})

    async def test_new_spool_in_the_middle_of_a_copy(self):
        await self.start_with_spools()
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        self.klipper.send(spool(1, 33))
        self.klipper.extrude(15.)
        await self.assert_used({11: 15., 22: 10., 33: 5.})

    async def test_toolhead_without_a_spool(self):
        await self.start_with_spools(second=None)
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        await self.assert_used({11: 10.})
        await self.activate(None)
        self.klipper.send(spool(0, None), spool(1, 22))
        self.klipper.extrude(14.)
        await self.assert_used({11: 10., 22: 4.})

    async def test_no_active_spool_and_none_for_t1(self):
        await self.start_with_spools(second=None, active=None)
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        await self.assert_used({})

    async def test_same_spool_for_both(self):
        await self.start_with_spools(second=11)
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        await self.assert_used({11: 20.})

    async def test_moonraker_starts_during_a_copy(self):
        await self.start_with_spools(
            **COPY, toolhead={"position": [0., 0., 0., 500.],
                              "extruder": "extruder"})
        self.klipper.extrude(503.)
        await self.assert_used({11: 3., 22: 3.})

    async def test_use_reaches_spoolman(self):
        await self.start_with_spools(sync_rate=1)
        self.klipper.send(COPY)
        self.klipper.extrude(10.)
        for _ in range(100):
            if len(self.spoolman.used) == 2:
                break
            await asyncio.sleep(.05)
        self.assertEqual(self.spoolman.used, {11: 10., 22: 10.})

    async def test_without_spoolman_the_reason_is_in_the_log(self):
        info = await self.start(spoolman=False)
        self.assertIn("spoolman_idex", info["failed_components"])
        self.assertIn("[spoolman_idex] needs [spoolman]", self.log.read_text())


class NotSwitchedOnTest(MoonrakerTest):
    """The file is on every printer, but works only with its section."""

    async def test_nothing_changes(self):
        info = await self.start(**spool(0, 11), **spool(1, 22))
        self.assertNotIn("spoolman_idex", info["components"])


if __name__ == "__main__":
    unittest.main()
