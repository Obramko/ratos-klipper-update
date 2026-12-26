"""Check that every test config starts and runs a short script on one stack.

Usage: smoke.py <old|new>
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import stack


def check(name, which):
    lines = ["G28", "G1 X100 Y100 F6000"]
    try:
        result = stack.run_scenario(
            which, name, [{"name": g, "gcode": g} for g in lines])
    except stack.KlippyFailed as failure:
        return name, str(failure)[-600:]
    errors = [r["error"] for r in result if r["error"]]
    return name, "; ".join(errors)


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda n: check(n, sys.argv[1]),
                                stack.ALL_CONFIGS))
    for name, problem in results:
        print("%-28s %s" % (name, problem or "ok"))
    sys.exit(any(p for _, p in results))
