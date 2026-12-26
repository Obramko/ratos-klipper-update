"""Compare machine snapshots of the original and the ported stack."""
import json
from fnmatch import fnmatchcase
from pathlib import Path

ACCEPTED = Path(__file__).with_name("accepted.json")
POSITION_TOLERANCE = 1e-5  # mm


def load_accepted():
    """Known differences, each with the reason why it is right."""
    return json.loads(ACCEPTED.read_text())


def _flatten(value, path=""):
    if isinstance(value, dict):
        items = value.items()
    elif isinstance(value, (list, tuple)):
        items = enumerate(value)
    else:
        yield path, value
        return
    empty = True
    for key, item in items:
        empty = False
        yield from _flatten(item, "%s.%s" % (path, key) if path else str(key))
    if empty:
        yield path, "<empty>"


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _equal(field, old, new, tolerance_steps):
    if _is_number(old) and _is_number(new):
        steps = field.startswith("steppers.") and field.endswith(
            (".mcu", ".travel"))
        limit = tolerance_steps if steps else POSITION_TOLERANCE
        # Written this way round so that NaN counts as different
        return old == new or abs(old - new) <= limit
    return old == new


def _is_accepted(rules, config, step, field, old, new):
    for rule in rules:
        if (fnmatchcase(config, rule.get("config", "*"))
                and fnmatchcase(step, rule["step"])
                and fnmatchcase(field, rule["field"])
                and ("old" not in rule or rule["old"] == old)
                and ("new" not in rule or rule["new"] == new)):
            return True
    return False


def compare(old, new, tolerance_steps=1, accepted=(), config=""):
    """Return one line per difference; an empty list means they agree."""
    found = []
    if [s["name"] for s in old] != [s["name"] for s in new]:
        found.append("different steps: %s / %s" % (
            [s["name"] for s in old], [s["name"] for s in new]))
    for index, (a, b) in enumerate(zip(old, new)):
        a, b = dict(_flatten(a)), dict(_flatten(b))
        for field in sorted(set(a) | set(b)):
            x, y = a.get(field, "<missing>"), b.get(field, "<missing>")
            if _equal(field, x, y, tolerance_steps):
                continue
            step = str(a.get("name"))
            if not _is_accepted(accepted, config, step, field, x, y):
                found.append("%d %r %s: %r -> %r" % (index, step, field, x, y))
    return found
