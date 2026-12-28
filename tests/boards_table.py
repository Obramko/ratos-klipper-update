"""Compare the firmware of every board between the two Klipper versions.

Reads build/audit/boards (tests/compile_boards.sh) and prints a Markdown
table. "Identity" is what has to stay the same for the board to be flashed and
found again: chip, start address in flash, crystal, USB ids, serial number.
"""
import json
import re
from pathlib import Path

BOARDS = Path(__file__).resolve().parent.parent / "build/audit/boards"
IDENTITY = ("CONFIG_MCU", "CONFIG_FLASH_APPLICATION_ADDRESS",
            "CONFIG_FLASH_BOOT_ADDRESS", "CONFIG_CLOCK_REF_FREQ",
            "CONFIG_USBSERIAL", "CONFIG_SERIAL", "CONFIG_SERIAL_BAUD",
            "CONFIG_USB_VENDOR_ID", "CONFIG_USB_DEVICE_ID",
            "CONFIG_USB_SERIAL_NUMBER", "CONFIG_USB_SERIAL_NUMBER_CHIPID",
            "CONFIG_INITIAL_PINS", "CONFIG_FLASH_SIZE", "CONFIG_RAM_SIZE",
            "CONFIG_CANBUS_FREQUENCY", "CONFIG_STM32_DFU_ROM_ADDRESS")

# v0.14.0 replaced these with other commands on every board
REPLACED = {"i2c_read", "i2c_write", "i2c_set_software_bus",
            "spi_set_software_bus", "ldc1612_setup_home",
            "query_ldc1612_home_state"}


def config(path):
    return dict(re.findall(r"^(CONFIG_\w+)=(.*?)\s*$",
                           path.read_text(errors="replace"), re.M))


def main():
    print("| Board | Chip | Start | Old | New | Size old / new / flash | "
          "Differences |\n|---|---|---|---|---|---|---|")
    for new in sorted((BOARDS / "new").iterdir()):
        old = BOARDS / "old" / new.name
        status = [(d / "status").read_text().strip() for d in (old, new)]
        want, before, after = (config(p) for p in (
            new / "requested.config", old / "final.config",
            new / "final.config"))
        notes = ["%s %s → %s" % (k[7:], before.get(k), after.get(k))
                 for k in IDENTITY if before.get(k) != after.get(k)]
        if before.get("CONFIG_CLOCK_FREQ") != after.get("CONFIG_CLOCK_FREQ"):
            notes.append("clock %d → %d MHz" % tuple(
                int(c["CONFIG_CLOCK_FREQ"]) // 10**6 for c in (before, after)))
        if want.get("CONFIG_MCU") != after.get("CONFIG_MCU"):
            notes.append("asks for %s" % want.get("CONFIG_MCU"))
        lost = []
        if all(s == "ok" for s in status):
            c = [set(json.loads((d / "klipper.dict").read_text())["commands"])
                 for d in (old, new)]
            names = [{x.split()[0] for x in s} for s in c]
            lost = sorted(names[0] - names[1] - REPLACED)
        if lost:
            notes.append("commands gone: " + ", ".join(lost))
        sizes = [next((str(f.stat().st_size) for f in d.glob("klipper.*")
                       if f.suffix != ".dict"), "-") for d in (old, new)]
        flash = after.get("CONFIG_FLASH_SIZE")
        print("| %s | %s | %s | %s | %s | %s / %s / %s | %s |" % (
            new.name, after.get("CONFIG_MCU", '"linux"').strip('"'),
            after.get("CONFIG_FLASH_APPLICATION_ADDRESS", "-"),
            *("ok" if s == "ok" else "**fails**" for s in status), *sizes,
            int(flash, 16) if flash else "-", "; ".join(notes)))


main()
