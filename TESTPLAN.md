# 🧪 Hardware test plan

**English** · [Українська](TESTPLAN.uk.md)

Do these tests after [UPGRADE.md](UPGRADE.md), from the safest to the riskiest.

> [!CAUTION]
> **Do them in order, and stop at the first one that fails.** Stand next to the printer with a hand on the power switch: a mistake here can drive two toolheads into each other or the nozzle into the bed.

| Test | What moves |
|---|---|
| 1. [The software starts](#1-the-software-starts-nothing-moves) | Nothing |
| 2. [Every motor turns](#2-every-motor-turns-one-at-a-time) | One motor at a time, 1 mm |
| 3. [X and Y homing](#3-x-and-y-homing-at-reduced-current-and-speed) | Carriages and gantry, slowly |
| 4. [Carriage limits](#4-single-carriages-and-their-limits) | ⚠️ One carriage towards the other |
| 5. [COPY and MIRROR](#5-copy-and-mirror) | ⚠️ Both carriages |
| 6. [Z homing](#6-z-homing) | ⚠️ The bed towards the nozzle |
| 7. [Bed mesh](#7-bed-mesh) | The toolhead above the bed |
| 8. [RatOS macros](#8-ratos-macros) | ⚠️ Tool changes, at the end at full speed |
| 9. [VAOC](#9-vaoc) | ⚠️ The nozzle onto its switch |
| 10. [Heaters and extruders](#10-heaters-and-extruders) | Extruders |
| 11. [First prints](#11-first-prints) | Everything |
| 12. [After all of this has passed](#12-after-all-of-this-has-passed) | Everything |

🎯 what the test checks · ✅ what must happen · 🛑 when to stop or cut the power

**How to stop.** Cutting the power always works. `M112` and the emergency stop button in Mainsail only work while the software does. Afterwards move the carriages apart by hand before you power on again, then `FIRMWARE_RESTART`.

**If a test fails,** save `~/printer_data/logs/klippy.log` before restarting and write down the test number. Then stop there or go to [ROLLBACK.md](ROLLBACK.md).

**The numbers** are for my printer: 500 mm bed, `safe_distance: 55`, left carriage from -59.6, right carriage up to 558.4. Every command block was run offline with its config, so a command that is refused where the plan doesn't say so is a finding. My own results are in [docs/STATUS.md](docs/STATUS.md).

**Before you start:** clean the nozzles, clear the bed, leave the heaters off. Enter the commands in the Mainsail console, one line at a time.

## 1. The software starts, nothing moves

🎯 The boards answer and every endstop is the right one.

1. ✅ Mainsail shows Klipper as ready, without errors.
2. ✅ In *Machine*, `mcu`, `toolboard_t0`, `toolboard_t1` and `rpi` show the same new version as the host. An older one was not flashed.
3. ✅ The hardware page of the configurator shows the version of each board and no "unresponsive". It stops and starts Klipper for this, so never open it while printing.
4. ✅ Temperatures of both hotends and the bed are plausible, and the fans react.
5. ✅ `grep "json encoding error" ~/printer_data/logs/klippy.log` over SSH prints nothing.
6. Endstops:

```gcode
QUERY_ENDSTOPS
```

✅ All are `open`. Only `stepper_z`, which is Beacon, may be `TRIGGERED` when the bed is close to the nozzle.

✅ Hold each X and Y endstop by hand and repeat: only that one is `TRIGGERED`. The left carriage is `stepper_x`, the right one `dual_carriage`.

7. The nozzle switch of VAOC, next to the camera:

```gcode
Z_OFFSET_QUERY_PROBE
```

✅ `probe: open`, and `probe: TRIGGERED` while you hold the switch down.

🛑 **Stop if** an endstop does not react or the wrong one does. Homing would run into the frame.

## 2. Every motor turns, one at a time

🎯 Every motor is the right one and turns the right way.

With the motors off (`M84`), push each carriage by hand about a third of the bed away from its own side, and the gantry to the middle. Leave at least 20 mm between the nozzles and the bed.

```gcode
M84
STEPPER_BUZZ STEPPER=stepper_x
STEPPER_BUZZ STEPPER=dual_carriage
STEPPER_BUZZ STEPPER=stepper_y
STEPPER_BUZZ STEPPER=stepper_y1
STEPPER_BUZZ STEPPER=stepper_z
STEPPER_BUZZ STEPPER=stepper_z1
STEPPER_BUZZ STEPPER=stepper_z2
M84
```

✅ Each motor moves 1 mm back and forth ten times. `stepper_x` moves only the left carriage and `dual_carriage` only the right one, both to the right first.

🛑 **Stop if** another motor moves, the first movement goes the wrong way, or a motor hums without moving.

## 3. X and Y homing at reduced current and speed

🎯 The carriages home outwards and stop at their endstops.

The bed needs at least 150 mm of free travel downwards: every `G28 X` or `G28 Y` lowers it by 15 mm while Z is not homed.

The block halves the current, so that a collision loses steps instead of pushing on, and lowers the speed to match. Both last until the next restart. **After a restart or an emergency stop enter the whole block again,** before any `G28`.

```gcode
SET_TMC_CURRENT STEPPER=stepper_x CURRENT=0.8
SET_TMC_CURRENT STEPPER=dual_carriage CURRENT=0.8
SET_TMC_CURRENT STEPPER=stepper_y CURRENT=0.8
SET_TMC_CURRENT STEPPER=stepper_y1 CURRENT=0.8
SET_VELOCITY_LIMIT VELOCITY=100 ACCEL=1000
SET_GCODE_VARIABLE MACRO=RatOS VARIABLE=macro_travel_speed VALUE=50
SET_GCODE_VARIABLE MACRO=RatOS VARIABLE=macro_travel_accel VALUE=1000
SET_GCODE_VARIABLE MACRO=RatOS VARIABLE=toolchange_travel_speed VALUE=50
SET_GCODE_VARIABLE MACRO=RatOS VARIABLE=toolchange_travel_accel VALUE=1000
G28 X
G28 Y
```

✅ In exactly this order:

1. `G28 X` lowers the bed by 15 mm if Z is not homed.
2. The carriages go **outwards**, one after the other: the left one to the left end, the right one to the right end. Each touches its endstop, backs off and touches it again.
3. The right carriage stays at the right end, 2 mm from its endstop. **Only then** the left one moves to X=250.
4. `G28 Y` moves the gantry to its endstop and then to Y=250.

✅ Repeat both commands three times: the positions are the same each time.

🛑 **Cut the power if** a carriage moves towards the middle before both endstops have been touched, keeps pushing after reaching its endstop, or the right carriage travels towards the middle.

## 4. Single carriages and their limits

🎯 The software refuses to bring the carriages too close together. **This is the most important test:** if it fails, go back to stock RatOS.

```gcode
G90
G1 X100 Y100 F3000
G1 X250 Y250
SET_DUAL_CARRIAGE CARRIAGE=1
G1 X450 F3000
G1 X305.5 F1200
```

✅ The left carriage goes to the middle and stays. The right one stops 55.5 mm from it. Measure: this must match the distance between the nozzles.

The next move would be 1.5 mm too close:

```gcode refused
G1 X304 F600
```

✅ Refused with `Move out of range`, and nothing moves. Then the other direction:

```gcode
G1 X500 F3000
SET_DUAL_CARRIAGE CARRIAGE=0
G1 X444.5 F1200
```

```gcode refused
G1 X446 F600
```

✅ Refused again, and nothing moves.

🛑 **Cut the power if** one of the two refused moves is carried out.

## 5. COPY and MIRROR

🎯 In COPY both carriages move the same way, in MIRROR against each other.

```gcode
G1 X0 F3000
SET_DUAL_CARRIAGE CARRIAGE=1
G1 X300
SET_DUAL_CARRIAGE CARRIAGE=1 MODE=COPY
G1 X50 F1800
G1 X20 Y200
SET_DUAL_CARRIAGE CARRIAGE=1 MODE=PRIMARY
G1 X500 F3000
SET_DUAL_CARRIAGE CARRIAGE=0
G1 X0
SET_DUAL_CARRIAGE CARRIAGE=1 MODE=MIRROR
G1 X50 F1800
G1 X20 Y250
```

✅ COPY: the left carriage goes to 50 and the right one from 300 to 350.

✅ MIRROR: the left one goes to 50 and the right one from 500 to 450.

Here they would meet in the middle:

```gcode refused
G1 X230 F600
```

✅ Refused, and nothing moves. The left carriage can't copy or mirror either:

```gcode refused
SET_DUAL_CARRIAGE CARRIAGE=0 MODE=COPY
```

✅ Refused. Back to normal:

```gcode
SET_DUAL_CARRIAGE CARRIAGE=0
G1 X100 F3000
```

🛑 **Cut the power if** in COPY the gap changes, or in MIRROR both carriages move the same way.

## 6. Z homing

🎯 Beacon stops the bed before the nozzle touches it. **Watch the gap, not the screen.**

**First with a steel spatula.** The command below homes X and Y, then moves the bed up. While the bed is still at least 50 mm away, push the spatula flat under the Beacon coil, **level with the nozzle tip or up to 1 mm below it**. Keep it there until the command ends, because the new Klipper homes Z with two attempts.

```gcode
G28
```

✅ The bed stops at once. Then the command may end in two ways, and both are good:

- normally, with two `probe at` lines;
- with `Toolhead stopped outside of the probe's range`: the spatula was too close to the coil.

**Then without it.** Take the spatula away and run `G28` again. Send nothing else in between, because the Z position from the spatula was wrong.

✅ The bed stops about 2 mm from the nozzle, then lowers.

🛑 **Cut the power if** the gap gets below 1 mm. Nothing touches here, and the bed does not slow down before it stops at 2 mm.

**Accuracy and tilt:**

```gcode
PROBE_ACCURACY
Z_TILT_ADJUST
G28 Z
PROBE_ACCURACY
```

✅ The range of `PROBE_ACCURACY` is what it was before the upgrade. In `Z_TILT_ADJUST` each round has a smaller range than the one before.

**The first touch of the nozzle.** It must be clean and cold:

```gcode
G1 X250 Y250 Z10 F3000
PROBE PROBE_METHOD=contact SAMPLES=1
G28 Z
```

🛑 **Cut the power if** the bed keeps pushing after the touch.

## 7. Bed mesh

🎯 The probe offset is right.

```gcode
BED_MESH_CALIBRATE PROFILE=porttest
BED_MESH_CLEAR
```

✅ The toolhead scans the bed without touching it. Compared with an old mesh in Mainsail the shape is the same, with differences of a few hundredths of a millimetre.

🛑 **Stop and don't print if** the mesh is shifted by about 2 mm: the probe offset is wrong.

## 8. RatOS macros

🎯 Tool changes, COPY and MIRROR work through RatOS's macros. **First slowly:** the current and speed from test 3 still apply.

```gcode
G1 Z20 F600
T1
T0
T1
IDEX_PARK
IDEX_COPY
G1 X200 Y100 F6000
IDEX_SINGLE
IDEX_MIRROR
G1 X200 Y150 F6000
IDEX_SINGLE
T0
```

✅ The parked carriage is at its outer end before the other one comes. In COPY and MIRROR, X=250 is the middle of both parts, so X=200 is 50 mm to the left of it.

**Then at full speed.** Enter `FIRMWARE_RESTART`, home with the command below, and run the block above again. These are the first moves at up to 600 mm/s, so keep a hand on the switch.

```gcode
G28
```

Leave the printer alone with motors on for a minute, then `M84` and `G28` again.

✅ No error in the console.

## 9. VAOC

🎯 Camera, controls and nozzle switch work, and the offsets are still right.

🛑 **Does the page show empty settings instead of yours?** Stop, don't save anything, and keep the backup from the upgrade. With `force_logins: True` the page takes your login from Fluidd or asks for one.

Level the bed first; a restart of Klipper releases the Z motors:

```gcode
G28
```

```gcode
Z_TILT_ADJUST
```

```gcode
G28
```

Open the VAOC page in the configurator and start a calibration without changing anything yet.

- ✅ The left toolhead arrives over the camera first. The right one comes when you select it.
- ✅ The controls move the nozzle by the distance shown.
- **Before measuring the Z offset** press the nozzle switch by hand and enter the command below. ✅ `TRIGGERED` while pressed, `open` when released.

```gcode
Z_OFFSET_QUERY_PROBE
```

- **Then let the page measure it.** The nozzle goes down onto the switch at 3 mm/s. 🛑 **Cut the power if** the bed keeps moving after the switch clicks.
- ✅ The offsets are within a few hundredths of a millimetre of the stored ones. 🛑 More than 0.2 mm off? Don't save, and repeat test 3.

## 10. Heaters and extruders

🎯 Every heater and extruder belongs to its own toolhead.

Heat one hotend, then the other, then the bed. Extrude 20 mm with each toolhead.

- ✅ The right extruder turns for `T0` and for `T1`, and both turn in COPY.
- ✅ In COPY, `LOAD_FILAMENT TOOLHEAD=1` is refused and no extruder turns.

## 11. First prints

🎯 Everything together. Watch the start macro and the whole first layer.

1. A 20 mm cube with the left toolhead.
2. The same with the right toolhead.
3. A small two-colour print with many tool changes.
4. A COPY print, then a MIRROR print.
5. A pause and resume in one of them.

🛑 **Stop if** the first layer is much higher or lower than before, or layers shift in X or Y.

## 12. After all of this has passed

1. Open Realtime Analysis in the configurator. ✅ It draws.
2. Measure the input shapers again with `GENERATE_SHAPER_GRAPHS`, because Klipper measures a little differently now. Enter the values as before, in `variable_shaper_*`. 🛑 **Never in `[input_shaper]`**: Klipper would refuse to start.
3. If you want phase correction, install it now: [UPGRADE.md](UPGRADE.md#phase-correction).

**After each later Beacon update** repeat test 6 from its beginning, with a hand on the switch.
