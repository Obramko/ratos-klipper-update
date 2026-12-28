# Upgrading the printer

**English** · [Українська](UPGRADE.uk.md)

From stock RatOS 2.1.3 (Klipper v0.12.0-402-g2817b348) to RatOS 2.1.3 on Klipper v0.14.0. **None of this has run on a real printer.** The update scripts were tested in a container, the motion in Klipper's batch mode. What that leaves open is in [RISKS.md](RISKS.md).

Plan for one session without interruption: after step 4 the printer does not work until step 6 is done. Do not start with a print waiting. The way back from every step is in [ROLLBACK.md](ROLLBACK.md).

Run the commands over SSH as the user `pi`. Your printer.cfg and macros stay as they are.

## 1. Check the starting point

```bash
git -C ~/klipper rev-parse HEAD && git -C ~/klipper status --short --untracked-files=no
```

Expected: `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da` and nothing below it. If files are listed, the migration will refuse to run: save your changes first.

```bash
git -C ~/ratos-configurator rev-parse HEAD && git -C ~/ratos-configurator branch --show-current && git -C ~/ratos-configurator status --short --untracked-files=no
```

Expected: `20e582a9ff84c31bafd2f1db2f1b9921be7e6f57`, `v2.1.x-deployment-2`, and no files. **With another commit, stop:** RatOS has been updated since this port was made, and the port has to be rebuilt for the new version first (see [the end of this page](#later-updates)).

## 2. Back up

The most reliable way back is an image of the SD card. Make one if you can. In any case:

```bash
mkdir -p ~/before-port && cp -a ~/printer_data/config ~/before-port/ && cp -a ~/printer_data/database ~/before-port/ && git -C ~/beacon rev-parse HEAD > ~/before-port/beacon-commit && ~/klippy-env/bin/pip freeze > ~/before-port/klippy-env.txt && ls ~/before-port
```

Copy `~/before-port` to another computer. It contains your Moonraker logins, so do not publish it.

Do **not** update Beacon now, even if Mainsail offers it. One change at a time.

### Shaper values in `[input_shaper]`

This printer has none. If yours is an IDEX and `[input_shaper]` in its `printer.cfg` contains `shaper_freq_…` or `shaper_type_…`, also in the saved part at the end, move the values to the `variable_shaper_…` settings of the RatOS macros and empty the section. The new Klipper does not start otherwise.

## 3. Stop Klipper

Move the carriages apart and the bed well down first, then:

```bash
sudo systemctl stop klipper
```

## 4. Switch the configurator to the fork

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Obramko/RatOS-configurator.git && git remote set-branches origin v2.1.x-mainline-deployment && git fetch origin v2.1.x-mainline-deployment && git checkout -B v2.1.x-mainline-deployment --track origin/v2.1.x-mainline-deployment
```

```bash
sudo systemctl restart ratos-configurator
```

Open the configurator in the browser and wait until it loads. The next step needs it.

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

This is RatOS's own update script. It moves `~/klipper` to the fork and links the modules. The last line must say that the update completed successfully. Then check:

```bash
git -C ~/klipper describe --tags --long && git -C ~/klipper rev-parse HEAD
```

Expected: `v0.14.0-7-g74a002d5` (Git may show one more character) and `74a002d5ceceb0c1e813b3d1e648cb29c364d07b`.

```bash
sudo systemctl restart moonraker
```

## 5. Flash every board

The new Klipper does not work with the old firmware. RatOS does not reflash by itself in this case, because its hook runs only after a normal `git pull`.

Leave the SD card slot of the Octopus empty.

```bash
ratos flash
```

This flashes one board after the other. Klipper starts in between and shows a protocol error until all boards are done. That is expected. "Attempting to recover" is RatOS's second try, not yet a failure.

**A success message is not proof.** RatOS reports success when the board is there again, even if nothing was written to it. So check that all three boards came back, and check their versions in step 6:

```bash
ls -l /dev/RatOS/
```

There must be `btt-octopus-11`, `btt-ebb42-12-t0` and `btt-ebb42-12-t1`. If one is missing, look whether it waits in its bootloader:

```bash
lsusb -d 0483:df11
```

If this lists a device, flash that board with the DFU button on the hardware page of the configurator, one board at a time. If it lists nothing, repeat `ratos flash` once, then flash the board as you did the first time.

Then the Raspberry Pi itself, which Klipper uses as a fourth board (`rpi`). On this printer it still had firmware from July 2024, so earlier updates did not reach it. `ratos flash` reports success for it in any case, so do this too:

```bash
sudo systemctl stop klipper
```

```bash
cp ~/ratos-configurator/configuration/boards/rpi/firmware.config ~/klipper/.config && make -C ~/klipper olddefconfig && make -C ~/klipper clean && make -C ~/klipper
```

```bash
sudo systemctl stop klipper_mcu && sudo make -C ~/klipper flash && sudo chown -R pi:pi ~/klipper && sudo systemctl start klipper_mcu
```

Beacon keeps its firmware.

## 6. Start and check

```bash
sudo systemctl start klipper
```

In Mainsail, *Machine* must show `v0.14.0-7-g…` for `mcu`, `toolboard_t0`, `toolboard_t1` and `rpi`. The first start takes longer, because Klipper compiles its C helper. A board with another version was not flashed: repeat step 5 for it.

If Klipper crashes at start while Fluidd is open, close Fluidd and restart. That crash was there before the port ([PLAN.md](PLAN.md), section 12).

**Do not home or print yet.** Go through [TESTPLAN.md](TESTPLAN.md) from test 1.

## What is different afterwards

- **Homing Z** prints two `probe at` lines.
- **Right after `G28 X`** the left carriage may be limited by the parked right one. With your `safe_distance: 55` this changes nothing.
- **`QUERY_ENDSTOPS`** says `stepper_x` instead of `x`.
- **`PID_CALIBRATE`** now gives smaller values, down to about half, because Klipper corrected the calculation. Your saved values keep working, there is no need to calibrate again.
- **Input shapers** of the EI types were redefined. Measure again after the test plan with `GENERATE_SHAPER_GRAPHS` and enter the values as `variable_shaper_*`, as before. **Never put values into `[input_shaper]`:** on a printer with a second carriage the new Klipper then refuses to start.
- **`PROBE` and `PROBE_ACCURACY`** print heights relative to the bed, not to the probe offset.

## Things that would undo the port

- **"Recover" in Mainsail's update manager**, soft or hard, for Klipper. It may put stock Klipper back. If it happened, run step 4's `ratos-update.sh` again and check the commit.
- **Updating Klipper by hand** (`git pull` in `~/klipper`).

## Beacon updates

Beacon is not pinned. The port was tested with the version on your printer (`7c71e98`) and with the newest one at that time (`3ccd2e6`). For any later update:

1. Write down the current commit: `git -C ~/beacon rev-parse HEAD`.
2. Update Beacon alone, never together with Klipper and never before a print.
3. Repeat test 6 of the test plan from its beginning, with the hand on the power switch.

## Phase correction

Install it only after the whole test plan has passed, including the prints. Otherwise you cannot tell which change caused a problem. No flashing is needed.

```bash
cd ~ && git clone https://github.com/tetsu97/klipper-phase-correction.git && ./klipper-phase-correction/install.sh --version v0.17.0
```

The installer asks for the sudo password, links the plugin into `~/klipper/klippy/extras` and adds an entry to `moonraker.conf`. RatOS's updates leave this link alone. v0.17.0 is the version the port was tested with. Add to `printer.cfg`:

```ini
[phase_correction]
steppers: stepper_x, dual_carriage, stepper_y, stepper_y1
accel_chip: adxl345 toolboard_t0
accel_chip_dual_carriage: adxl345 toolboard_t1
calibration_margin: 40
```

```bash
sudo systemctl restart klipper
```

Before **every** calibration make the left toolhead active. With the right one active the plugin stops with `Mode=MIRROR is not supported for carriage=0`, before anything moves. A fix for its author is in [phase-correction/](phase-correction/ISSUE.md).

```gcode
G28
T0
PHASE_CORRECTION_CALIBRATE
```

The plugin moves both carriages by itself, including mirrored diagonal moves for the Y motors. It parks the waiting carriage at the outer end of its range. Keep the hand on the switch the first time. How to verify and save the result is in the [plugin's calibration guide](https://github.com/tetsu97/klipper-phase-correction/blob/main/docs/calibration.md).

## Later updates

The printer now follows the two forks, so new RatOS versions do not arrive by themselves. To take one over:

1. Set the new commits in [fork.conf](fork.conf).
2. Run `./rebuild.sh`. It stops if a patch does not apply any more or RatOS changed one of the patched files.
3. Delete `build/reference`, run `tests/run_all.sh`, and explain or fix every difference.
4. Push both branches from `build/fork/` to the forks, and Klipper's release tag with them. Without the tag the version numbers in the guides do not appear. **Never remove an old Klipper commit from its fork:** a printer that has not updated yet still needs the commit it is pinned to. Keep it with a tag.
5. On the printer, update through Mainsail as usual. Then flash all boards again (step 5) if the Klipper commit changed.

Klipper releases after v0.14.0 will need more work: `corexy_stepper_alloc`, which RatOS's kinematics use, is already gone on Klipper's master branch.
