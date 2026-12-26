"""Run one klippy checkout in batch mode and let its output drain.

Usage: run_klippy.py <klipper dir> <klippy arguments>

At end of input klippy disconnects without waiting for the serial writer
thread, which loses the tail of the output and may crash. Wait for it.
"""
import os
import runpy
import sys
import time


def main():
    klippy_dir = os.path.join(sys.argv.pop(1), "klippy")
    sys.path[0] = klippy_dir
    import serialhdl
    disconnect = serialhdl.SerialReader.disconnect

    def drain(self):
        deadline = time.monotonic() + 5.
        while self.serialqueue is not None and time.monotonic() < deadline:
            stats = dict(s.split("=", 1) for s in self.stats(
                time.monotonic()).split() if "=" in s)
            if stats.get("ready_bytes") == stats.get("upcoming_bytes") == "0":
                break
            time.sleep(.001)
        disconnect(self)

    serialhdl.SerialReader.disconnect = drain
    runpy.run_path(os.path.join(klippy_dir, "klippy.py"), run_name="__main__")


if __name__ == "__main__":
    main()
