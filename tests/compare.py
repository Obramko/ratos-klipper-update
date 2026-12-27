"""Compare machine snapshots of the original and the ported stack."""
import difflib
import json
import re
from fnmatch import fnmatchcase
from pathlib import Path

ACCEPTED = Path(__file__).with_name("accepted.json")
POSITION_TOLERANCE = 1e-5  # mm
TEXT_TOLERANCE = 2e-5  # decimal numbers inside messages
GAP_TOLERANCE = .003  # mm, nozzle to simulated bed; a Z step is .00125

# Klipper v0.14.0 sets the Z position twice while homing with a probe, the old
# version once. Each time it is rounded to a whole Z step of .00125 mm, so
# heights measured by a probe may differ by about one step.
PROBED_TOLERANCE = .0015  # mm
PROBED_STEPS = 2
PROBED_FIELD = re.compile(
    r"(gcode_)?position\.2$|steppers\.stepper_z\d?\.commanded$"
    r"|status\.bed_mesh\.")
Z_STEPS_FIELD = re.compile(r"steppers\.stepper_z\d?\.(mcu|travel)$")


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


def _limit(field, old, tolerance_steps, probed):
    if probed and Z_STEPS_FIELD.match(field):
        if field.endswith("mcu"):
            return PROBED_STEPS
        # Every probe attempt of a long run may add a step
        return 2 * PROBED_STEPS + 2e-5 * old
    if field.startswith("steppers.") and field.endswith((".mcu", ".travel")):
        return tolerance_steps
    if field == "gap":
        return GAP_TOLERANCE
    if probed and PROBED_FIELD.match(field):
        return PROBED_TOLERANCE
    return POSITION_TOLERANCE


def _equal(field, old, new, tolerance_steps, probed):
    if _is_number(old) and _is_number(new):
        limit = _limit(field, old, tolerance_steps, probed)
        # Written this way round so that NaN counts as different
        return old == new or abs(old - new) <= limit
    if isinstance(old, str) and isinstance(new, str) and old != new:
        return _equal_text(old, new, probed)
    return old == new


def _equal_text(old, new, probed):
    number = r"([-+]?\d+\.\d+)"
    old, new = re.split(number, old), re.split(number, new)
    if old[::2] != new[::2]:
        return False
    tolerance = PROBED_TOLERANCE if probed else TEXT_TOLERANCE
    for a, b, after in zip(old[1::2], new[1::2], old[2::2]):
        scale = 1.
        if re.match(r" ?[uµ]m\b", after):
            scale = 1000.
        elif probed and after.startswith("Hz"):
            scale = 1e5  # Beacon's coil changes by about 44 Hz per um
        if abs(float(a) - float(b)) > tolerance * scale:
            return False
    return True


def _drop_accepted_messages(old, new, rules, config, step):
    """Leave out messages that only one side has and a rule allows: field
    "responses.+" for new ones, "responses.-" for lost ones."""
    shapes = [[re.sub(r"[-+]?\d+\.\d+", "#", text) for text in side]
              for side in (old, new)]
    result = [], []
    for kind, a1, a2, b1, b2 in difflib.SequenceMatcher(
            None, *shapes, autojunk=False).get_opcodes():
        for texts, kept, field in ((old[a1:a2], result[0], "responses.-"),
                                   (new[b1:b2], result[1], "responses.+")):
            for text in texts:
                if kind not in ("insert", "delete") or not _is_accepted(
                        rules, config, step, field, text, text):
                    kept.append(text)
    return result


def _value_matches(rule, key, value):
    if key not in rule:
        return True
    if isinstance(rule[key], str) and isinstance(value, str):
        return fnmatchcase(value, rule[key])
    return rule[key] == value


def _within(rule, old, new):
    """A rule for a number says how large the difference may be."""
    if "within" not in rule:
        return True
    return (_is_number(old) and _is_number(new)
            and abs(old - new) <= rule["within"])


def _is_accepted(rules, config, step, field, old, new):
    for rule in rules:
        if (fnmatchcase(config, rule.get("config", "*"))
                and fnmatchcase(step, rule["step"])
                and fnmatchcase(field, rule["field"])
                and _value_matches(rule, "old", old)
                and _value_matches(rule, "new", new)
                and _within(rule, old, new)):
            return True
    return False


def compare(old, new, tolerance_steps=1, accepted=(), config="",
            probed=False):
    """Return one line per difference; an empty list means they agree.

    probed: the scenario measures the bed, allow one Z step of rounding.
    """
    found = []
    if [s["name"] for s in old] != [s["name"] for s in new]:
        found.append("different steps: %s / %s" % (
            [s["name"] for s in old], [s["name"] for s in new]))
    for index, (a, b) in enumerate(zip(old, new)):
        step = str(a.get("name"))
        if a.get("responses") != b.get("responses"):
            a, b = [dict(s, responses=r) for s, r in zip(
                (a, b), _drop_accepted_messages(
                    a.get("responses") or [], b.get("responses") or [],
                    accepted, config, step))]
        a, b = dict(_flatten(a)), dict(_flatten(b))
        for field in sorted(set(a) | set(b)):
            x, y = a.get(field, "<missing>"), b.get(field, "<missing>")
            if _equal(field, x, y, tolerance_steps, probed):
                continue
            if not _is_accepted(accepted, config, step, field, x, y):
                found.append("%d %r %s: %r -> %r" % (index, step, field, x, y))
    return found
