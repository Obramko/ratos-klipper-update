<!-- Text for an issue at https://github.com/tetsu97/klipper-phase-correction.
Not sent. The patch next to this file fixes it. -->

# IDEX: calibration stops with "Mode=MIRROR is not supported for carriage=0" when the second carriage is active

**Plugin:** 0.17.0 (`3872ac9`)
**Machine:** hybrid CoreXY IDEX with RatOS, whose `SET_DUAL_CARRIAGE` refuses COPY and MIRROR for the first carriage. As far as I can tell from the code, Kalico and Klipper before the generic dual carriage rework refuse it too.
**Found with:** Klipper v0.14.0 in batch mode (file output). Not tried on a real printer.

## Steps

1. `G28`
2. Make the second carriage active: `SET_DUAL_CARRIAGE CARRIAGE=1`
3. `PHASE_CORRECTION_CALIBRATE`

## What happens

The calibration ends with `Mode=MIRROR is not supported for carriage=0`. Nothing has moved, and the carriage modes are restored.

With the first carriage active it works: the Y motors are measured with the first carriage PRIMARY and the second in MIRROR.

## Why

For the Y motors both MIRROR combinations are suitable, and `idex.options()` puts the one with the active carriage as PRIMARY first. With the second carriage active that means MIRROR for the first one. `Runner._motor_vector()` calls `self.idex.modes(setup)` outside the inner `try`, so the refusal ends the search instead of moving on to the opposite combination, which would be accepted.

## Suggested fix

Treat a refused mode like a mode in which the motor does not turn alone: note the reason and try the next one. The attached patch does that and adds a unit test, which fails without the change.

**Workaround:** activate the first carriage before calibrating.
