"""Record the original stack's behaviour, and compare the ported stack to it.

Usage:
  differential.py record          run every scenario on the original stack
  differential.py compare         run them on the ported stack and compare
  differential.py repeat          compare the original stack with itself
Optional: --config GLOB --scenario NAME --jobs N
"""
import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase

import stack
from compare import compare, load_accepted
from scenarios import SCENARIOS

REFERENCE = stack.BUILD / "reference"


def cases(config="*", scenario="*"):
    for name in stack.ALL_CONFIGS:
        for key, function in SCENARIOS.items():
            if fnmatchcase(name, config) and fnmatchcase(key, scenario):
                steps = function(name)
                if steps:
                    yield name, key, steps


def log_problems(log):
    """Warnings in the log that no snapshot shows."""
    body = log.rpartition("=======================")[2]
    return sorted(set(re.findall(
        r"^.*(?:reactor pause disabled|Internal error|Traceback|"
        r"Unhandled exception|Timer too close|stepcompress).*$", body, re.M)))


def record(case):
    name, key, steps = case
    try:
        result, log = stack.run("old", name, steps)
    except stack.KlippyFailed as failure:
        return case, [str(failure)[-3000:]], 0
    target = REFERENCE / name / (key + ".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(
        {"steps": result, "log": log_problems(log)}, sort_keys=True))
    return case, [], len(result)


def check(case, which="new"):
    name, key, steps = case
    reference = json.loads(
        (REFERENCE / name / (key + ".json")).read_text())
    try:
        result, log = stack.run(which, name, steps)
    except stack.KlippyFailed as failure:
        return case, [str(failure)[-3000:]], 0
    found = compare(reference["steps"], result, accepted=load_accepted(),
                    config=name, probed=key in ("probing", "printing"))
    found += ["log: " + line for line in log_problems(log)
              if line not in reference["log"]]
    return case, found, len(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("record", "compare", "repeat"))
    parser.add_argument("--config", default="*")
    parser.add_argument("--scenario", default="*")
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--lines", type=int, default=15)
    args = parser.parse_args()
    start = time.monotonic()
    function = {"record": record, "compare": check,
                "repeat": lambda case: check(case, "old")}[args.action]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(function, cases(args.config, args.scenario)))
    failed = steps = 0
    for (name, key, _), problems, count in results:
        steps += count
        if problems:
            failed += 1
            print("FAILED %s %s: %d differences" % (name, key, len(problems)))
            for line in problems[:args.lines]:
                print("   ", line)
    print("%s: %d runs, %d snapshots, %d failed, %.0f s" % (
        args.action, len(results), steps, failed, time.monotonic() - start))
    return failed != 0


if __name__ == "__main__":
    sys.exit(main())
