# Hardware test plan

**English** · [Українська](TESTPLAN.uk.md)

One printer has gone through these tests as far as the first cube in test 11, see [the results](docs/STATUS.md). Yours is a different machine. The tests go from safest to riskiest. **Do them in order, and do not continue after a test that fails.** Do [UPGRADE.md](UPGRADE.md) first, up to and including flashing.

**How to stop:** stand next to the printer with a hand on the power switch. Cutting power always works. `M112` and the emergency stop button in Mainsail only work while the software does. After an emergency stop, move the carriages apart by hand before you power on again, then `FIRMWARE_RESTART`.

**If a test fails:** save `~/printer_data/logs/klippy.log` before restarting, note the step number, and either stop there or go to [ROLLBACK.md](ROLLBACK.md).

The numbers are for the owner's printer: 500 mm bed, `safe_distance: 55`, left carriage from -59.6, right carriage up to 558.4. Every command block below was run offline on the ported software with this printer's config (`tests/test_testplan.py`), so a command that is refused where the plan does not expect it is a finding.

Before you start: clean the nozzles, take anything loose off the bed, leave the heaters off. Enter the commands in the Mainsail console, one line at a time.

## 1. The software starts, nothing moves

1. Mainsail shows Klipper as ready, without errors.
2. In *Machine*, all MCUs (`mcu`, `toolboard_t0`, `toolboard_t1`, `rpi`) show the same new version as the host. An older one was not flashed. `ratos flash` must have reported 4/4.
3. The hardware page of the RatOS configurator shows the version of each board and no "unresponsive". The page stops and starts Klipper for this, so never open it while printing.
4. Temperatures of both hotends and the bed are plausible. Fans react.
5. `grep "json encoding error" ~/printer_data/logs/klippy.log` over SSH prints nothing.
6. Endstops:

```gcode
QUERY_ENDSTOPS
```

All must be `open`. Only `stepper_z`, which is Beacon, may read `TRIGGERED` when the bed is close to the nozzle. Hold each X and Y endstop by hand and repeat: only that one becomes `TRIGGERED`. Left carriage: `stepper_x`. Right carriage: `dual_carriage`. Klipper v0.14.0 prints `stepper_x` where the old version printed `x`; nothing in RatOS reads these names.

7. The nozzle sensor of VAOC has its own command. Nothing moves:

```gcode
Z_OFFSET_QUERY_PROBE
```

It must answer `probe: open`. Hold the sensor next to the camera down and repeat: `probe: TRIGGERED`.

**Stop if** an endstop does not react or the wrong one does. Homing would then run into the frame.

## 2. Every motor turns, one at a time

Push both carriages by hand to about a third of the bed from their own side, and the gantry to the middle. The motors must be off (`M84`) for that.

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

First check that there are at least 20 mm between the nozzles and the bed. Each motor moves 1 mm back and forth ten times. `stepper_x` moves only the left carriage, first to the right. `dual_carriage` moves only the right one, first to the right.

**Stop if** another motor moves, the first movement goes the wrong way, or a motor hums without moving.

## 3. X and Y homing at reduced current and speed

The bed needs at least 150 mm of free travel downwards: every `G28 X` or `G28 Y` lowers it by 15 mm while Z is not homed.

At 0.8 A instead of 1.6 A the motors lose steps in a collision instead of pushing on. They are also weaker, so the block lowers the speed too. Without that RatOS's macro moves to the middle at 600 mm/s after homing, and on the first printer the Y motors seem to have stalled there. All of this lasts until the next restart. After a restart or an emergency stop enter the whole block again, before any `G28`.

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

What must happen, in this order:

1. `G28 X` lowers the bed by 15 mm if Z is not homed.
2. The carriages go **outwards**, one after the other: the left one to the left end, the right one to the right end. Each touches its endstop, backs off and touches it again.
3. The right carriage stays at the right end, parked 2 mm away from its endstop. **Only then** RatOS's macro moves the left one to X=250.
4. `G28 Y` moves the gantry to its Y endstop and then to Y=250.

**Cut the power if** a carriage moves towards the middle before both endstops have been touched, keeps pushing after reaching its endstop, or the right carriage travels towards the middle.

Repeat both commands three times; the positions must be the same each time.

## 4. Single carriages and their limits

Slow moves with the carriages far apart. Keep the hand on the switch.

```gcode
G90
G1 X100 Y100 F3000
G1 X250 Y250
SET_DUAL_CARRIAGE CARRIAGE=1
G1 X450 F3000
G1 X305.5 F1200
```

The left carriage goes to the middle and stays. The right one stops 55.5 mm from it. Measure: this must match the distance between the nozzles.

The next move is 1.5 mm too close and **must be refused** with `Move out of range`, without any movement:

```gcode refused
G1 X304 F600
```

Then the other direction:

```gcode
G1 X500 F3000
SET_DUAL_CARRIAGE CARRIAGE=0
G1 X444.5 F1200
```

```gcode refused
G1 X446 F600
```

**Cut the power if** one of the two moves is carried out. **This is the most important test of the port:** if it fails, go back to stock.

## 5. COPY and MIRROR

Start far apart. In COPY both carriages move the same way, in MIRROR against each other.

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

COPY: the left carriage goes to 50 and the right one from 300 to 350. MIRROR: the left one goes to 50 and the right one from 500 to 450. 
In MIRROR they would meet in the middle. This must be refused without movement:

```gcode refused
G1 X230 F600
```

COPY and MIRROR for the left carriage must be refused as well:

```gcode refused
SET_DUAL_CARRIAGE CARRIAGE=0 MODE=COPY
```

```gcode
SET_DUAL_CARRIAGE CARRIAGE=0
G1 X100 F3000
```

**Cut the power if** in COPY the gap changes, or in MIRROR both carriages move the same way.

## 6. Z homing

The nozzle can hit the bed here. Watch the gap, not the screen.

First check that Beacon stops the bed. Home X and Y, wait until the bed is moving up and still at least 50 mm away, then push a steel spatula flat under the Beacon coil, **level with the nozzle tip or up to 1 mm below it**. The bed must stop at once. Keep the spatula there until the command ends, because Klipper v0.14.0 homes Z with two attempts.

Two results are good, as long as the bed stopped:

- The command ends normally.
- It ends with `Toolhead stopped outside of the probe's range`. The spatula was too close to the coil.

```gcode
G28
```

The console shows two `probe at` lines that the old version did not print. That is expected.

If the bed stopped at the spatula, take it away and run `G28` again. The Z position from the spatula was wrong, so do not send any other command in between. The bed must stop with about 2 mm between nozzle and bed, then lower.

**Cut the power if** the gap gets below 1 mm in proximity homing. There is no contact and no slowing down before the stop at 2 mm.

Then:

```gcode
PROBE_ACCURACY
Z_TILT_ADJUST
G28 Z
PROBE_ACCURACY
```

The range of `PROBE_ACCURACY` should be what it was before the upgrade. `Z_TILT_ADJUST` must converge: each round has a smaller range than the one before.

Then the first touch of the nozzle. It must be clean and cold:

```gcode
G1 X250 Y250 Z10 F3000
PROBE PROBE_METHOD=contact SAMPLES=1
G28 Z
```

**Cut the power if** the bed keeps pushing after the touch.

## 7. Bed mesh

```gcode
BED_MESH_CALIBRATE PROFILE=porttest
BED_MESH_CLEAR
```

The head scans the bed without touching it. Compare the mesh with an old one in Mainsail: same shape, differences of a few hundredths of a millimetre. A mesh shifted by about 2 mm means a wrong probe offset: **stop, do not print.**

## 8. RatOS macros

The motors still have half current and move slowly here.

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

The parked carriage must be at its outer end before the other one comes. In COPY and MIRROR RatOS shifts the coordinates so that X=250 is the middle of both parts; X=200 is 50 mm to the left of it.

Now enter `FIRMWARE_RESTART` to return to full current and speed, home, and run the block again. These are the first full-speed moves, up to 600 mm/s, so keep the hand on the switch:

```gcode
G28
```

Leave the printer alone with motors on for a minute, then `M84` and `G28` again. There must be no error in the console.

## 9. VAOC

With `force_logins: True` the page now uses your login from Fluidd or asks for one. Before you save anything, check that the page shows your stored settings and not empty ones. If it shows empty ones, stop: do not save, and keep the backup from the upgrade.

Open the VAOC page in the RatOS configurator and start a calibration without changing anything yet.

- The left toolhead must arrive over the camera first. The right one comes when you select it on the page.
- The controls must move the nozzle by the distance shown.
- Before measuring the Z offset, press the nozzle switch next to the camera by hand and enter the command below. It must answer `TRIGGERED` while pressed and `open` when released. Then let the page measure it, with the hand on the power switch: the nozzle goes down onto the switch at 3 mm/s. **Cut the power if** the bed keeps moving after the switch clicks.

```gcode
Z_OFFSET_QUERY_PROBE
```

- The measured offsets should be close to the stored ones: a few hundredths of a millimetre. If they are off by more than 0.2 mm, do not save, and check test 3 again.

## 10. Heaters and extruders

Heat one hotend, then the other, then the bed. Extrude 20 mm with each. Check that the right extruder turns for `T0` and `T1`, and in COPY both. In COPY, `LOAD_FILAMENT TOOLHEAD=1` must be refused and no extruder may turn.

## 11. First prints

1. A 20 mm cube with the left toolhead. Watch the start macro and the whole first layer.
2. The same with the right toolhead.
3. A small two-colour print with many tool changes.
4. A COPY print, then a MIRROR print.
5. A pause and resume in one of them.

**Stop if** the first layer is much higher or lower than before, or layers shift in X or Y.

## 12. After all of this has passed

Open Realtime Analysis in the configurator once and check that it draws. Measure the input shapers again with `GENERATE_SHAPER_GRAPHS`. The resonance measurement in Klipper v0.14.0 differs a little from the old one. Enter the values as before (`variable_shaper_*`), **never in `[input_shaper]`**: Klipper would refuse to start. Then install phase correction as described in [UPGRADE.md](UPGRADE.md#phase-correction).

**After each later Beacon update** repeat test 6 from the beginning, with the hand on the switch.
