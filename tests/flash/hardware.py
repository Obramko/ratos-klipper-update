#!/usr/bin/env python3
"""Stand-ins for the hardware and the system tools while flashing.

A board is Klipper's firmware for Linux behind a pseudo terminal. "Flashing"
one checks the image like the real thing would need it (linked for the address
dfu-util writes to, right USB serial number), then replaces the board by the
simulated firmware of the version found in the image. The device appears under
the serial number that is in the image, as udev would name it. Boards run as
"pi": they open a new terminal after a reset, and "pi" has to reach that too.

Installed under the names of the tools it replaces: lsusb, dfu-util, service,
systemctl. "plug <serial> <old|new>" connects a board, "dfu <serial>" puts it in
DFU mode, "installed <serial>" prints which firmware a board has, "version
<file>" the version of a firmware file, "klipper" whether Klipper runs.

What the next flashing of a board does: "fail <serial>" breaks off and leaves
the board in DFU mode, "refuse <serial>" writes nothing and the board runs its
old firmware, "leave-error <serial>" writes the firmware, but dfu-util ends with
an error while the board leaves DFU mode, as real boards often make it do.
"""
import json
import os
import re
import signal
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

BOARDS = Path("/run/boards")
LOG = Path("/run/hardware.log")
PLANS = ("fail", "refuse", "leave-error")
KLIPPER = Path("/run/klipper-state")
FIRMWARE = "/opt/firmware-%s/out/klipper.elf"


def log(*text):
    with LOG.open("a") as f:
        f.write(" ".join(map(str, text)) + "\n")


def link(name, target):
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        path.unlink()
    path.symlink_to(target)


def start(command, device, user):
    parent = Path(device).parent
    parent.mkdir(parents=True, exist_ok=True)
    if user != "root":
        parent.chmod(0o777)
    board = subprocess.Popen(command + ["-I", device], start_new_session=True,
                             user=user,
                             stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    for _ in range(100):
        if os.path.exists(device):
            break
        time.sleep(.05)
    else:
        sys.exit("%s did not start" % command)
    return board.pid


def plug(serial, version):
    device = "/dev/serial/by-path/usb-" + serial
    pid = start([FIRMWARE % version], device, "pi")
    # src/scripts/ratos.rules, and the rules file of the control board
    link("/dev/RatOS/" + serial, device)
    if serial == "btt-octopus-11":
        link("/dev/" + serial, device)
    save(serial, pid=pid, version=version, dfu=False)


def save(serial, **values):
    BOARDS.mkdir(exist_ok=True)
    (BOARDS / serial).write_text(json.dumps(dict(serial=serial, **values)))


def boards():
    return [json.loads(p.read_text()) for p in sorted(BOARDS.iterdir())]


def unplug(board):
    if board["pid"]:
        os.kill(board["pid"], signal.SIGKILL)
    for name in ("/dev/", "/dev/RatOS/", "/dev/serial/by-path/usb-"):
        if os.path.lexists(name + board["serial"]):
            os.unlink(name + board["serial"])


def enter_dfu(serial):
    board = json.loads((BOARDS / serial).read_text())
    unplug(board)
    save(serial, pid=0, version=board["version"], dfu=True)


def read_dictionary(data):
    for m in re.finditer(b"\x78\xda", data):
        try:
            return json.loads(zlib.decompressobj().decompress(data[m.start():]))
        except (zlib.error, ValueError):
            pass
    sys.exit("no Klipper firmware")


def read_image(path):
    data = Path(path).read_bytes()
    reset = struct.unpack("<I", data[4:8])[0]
    serial = re.search(rb"(?:b\x00t\x00t\x00)(?:[\x21-\x7e]\x00)+", data)
    dictionary = read_dictionary(data)
    return dict(size=len(data), reset=reset,
                serial=serial.group().decode("utf-16le"),
                version=dictionary["version"],
                mcu=dictionary["config"]["MCU"])


def dfu_util(args):
    log("dfu-util", *args)
    image = read_image(args[args.index("-D") + 1])
    address = int(args[args.index("-s") + 1].split(":")[0], 16)
    log("  image: %(mcu)s %(version)s serial=%(serial)s size=%(size)d "
        "reset=0x%(reset)x" % image)
    if not address <= image["reset"] < address + image["size"]:
        log("  REFUSED: image is not linked for 0x%x" % address)
        return 74
    if "-p" in args:
        # Boards on USB: tests/flash/run.sh names the port after the terminal
        port = args[args.index("-p") + 1]
        found = [b for b in boards() if not b["dfu"] and "1-1." + os.path.
                 basename(os.path.realpath("/dev/RatOS/" + b["serial"]))
                 == port]
    else:
        found = [b for b in boards() if b["dfu"]]
    if len(found) != 1:
        log("  REFUSED: %d boards there" % len(found))
        return 74
    plan = next((p for p in PLANS if planned(p, image["serial"])), None)
    unplug(found[0])
    if plan == "refuse":
        plug(found[0]["serial"], found[0]["version"])
        log("  REFUSED on purpose, the board runs its old firmware")
        return 74
    if plan == "fail":
        save(found[0]["serial"], pid=0, version="?", dfu=True)
        log("  FAILED on purpose, board stays in DFU mode")
        return 74
    (BOARDS / found[0]["serial"]).unlink()
    time.sleep(1)
    plug(image["serial"], "new" if image["version"].startswith("v0.14")
         else "old")
    # dfu-util 0.9 prints this after the last block, before leaving DFU mode
    print("File downloaded successfully")
    if plan == "leave-error":
        log("  written, but an ERROR on purpose while leaving DFU mode")
        print("dfu-util: Error during download get_status", file=sys.stderr)
        return 74
    return 0


def planned(plan, serial):
    path = Path("/run/plan-%s-%s" % (plan, serial))
    if not path.exists():
        return False
    path.unlink()
    return True


def service(args):
    log(os.path.basename(sys.argv[0]), *args)
    if "klipper" in args:
        KLIPPER.write_text("stopped" if "stop" in args else "running")
    if "klipper_mcu" in args and "restart" in args:
        subprocess.run(["pkill", "-f", "/usr/local/bin/klipper_mcu"])
        start(["/usr/local/bin/klipper_mcu"], "/tmp/klipper_host_mcu", "root")


def main():
    name, args = os.path.basename(sys.argv[0]), sys.argv[1:]
    if name == "lsusb":
        for b in boards():
            print("Bus 001 Device 004: ID %s" % (
                "0483:df11 STMicroelectronics STM Device in DFU Mode"
                if b["dfu"] else "1d50:614e OpenMoko, Inc. stm32"))
    elif name == "dfu-util":
        sys.exit(dfu_util(args))
    elif name in ("service", "systemctl"):
        service(args)
    elif args[0] == "plug":
        plug(*args[1:])
    elif args[0] == "dfu":
        enter_dfu(args[1])
    elif args[0] == "version":
        print(read_dictionary(Path(args[1]).read_bytes())["version"])
    elif args[0] in PLANS:
        Path("/run/plan-%s-%s" % (args[0], args[1])).touch()
    elif args[0] == "klipper":
        print(KLIPPER.read_text())
    elif args[0] == "installed":
        print(json.loads((BOARDS / args[1]).read_text())["version"])


main()
