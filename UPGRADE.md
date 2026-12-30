# 🚀 Upgrading the printer

**English** · [Українська](UPGRADE.uk.md)

From stock RatOS 2.1.3 to RatOS 2.1.3 on Klipper v0.14.0, with our configurator and, if you like, our Fluidd.

> [!WARNING]
> **Only one printer has been upgraded this way so far**, and its [tests](docs/STATUS.md) are not finished. Read [what is not verified](RISKS.md) before you start.

| Step | Does the printer work afterwards? |
|---|---|
| 1. [Check the starting point](#1-check-the-starting-point) | ✅ |
| 2. [Back up](#2-back-up) | ✅ |
| 3. [Stop Klipper](#3-stop-klipper) | ⏸️ until you start it again |
| 4. [Switch the configurator to the fork](#4-switch-the-configurator-to-the-fork) | ❌ |
| 5. [Flash every board](#5-flash-every-board) | ❌ |
| 6. [Start and check](#6-start-and-check) | 🧪 ready for the test plan |
| 7. [Install our Fluidd](#7-install-our-fluidd) | 🧪 ready for the test plan |

- **Do it in one go**, and not with a print waiting: from step 4 to step 6 the printer does not work.
- **Run the commands over SSH** as the user `pi`.
- **Your `printer.cfg` and macros stay as they are.** The one exception is in step 2.
- **You can go back** from every step: [ROLLBACK.md](ROLLBACK.md).

Board names and versions below are those of my V-Core 4 500 IDEX.

## 1. Check the starting point

```bash
git -C ~/klipper rev-parse HEAD && git -C ~/klipper status --short --untracked-files=no
```

✅ `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da` and nothing below it.

🛑 Files are listed? Save your changes first, or the upgrade will refuse to run.

```bash
git -C ~/ratos-configurator rev-parse HEAD && git -C ~/ratos-configurator branch --show-current && git -C ~/ratos-configurator status --short --untracked-files=no
```

✅ `20e582a9ff84c31bafd2f1db2f1b9921be7e6f57`, `v2.1.x-deployment-2`, and no files.

🛑 **Another commit? Stop here.** RatOS has been updated since, and this project has to be [rebuilt for the new version](#later-updates) first.

## 2. Back up

Make an image of the SD card if you can: it is the most reliable way back. In any case run this:

```bash
mkdir -p ~/before-port && cp -a ~/printer_data/config ~/before-port/ && cp -a ~/printer_data/database ~/before-port/ && git -C ~/beacon rev-parse HEAD > ~/before-port/beacon-commit && ~/klippy-env/bin/pip freeze > ~/before-port/klippy-env.txt && ls ~/before-port
```

Copy `~/before-port` to another computer. It contains your Moonraker logins, so don't publish it.

- **Don't update Beacon now**, even if Mainsail offers it. One change at a time.
- **IDEX with values in `[input_shaper]`?** If `printer.cfg` has `shaper_freq_…` or `shaper_type_…` there, also in the saved part at the end, move them to the `variable_shaper_…` settings of the RatOS macros and leave the section empty. The new Klipper does not start otherwise.

## 3. Stop Klipper

Move the carriages apart and the bed well down first.

```bash
sudo systemctl stop klipper
```

## 4. Switch the configurator to the fork

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Obramko/RatOS-configurator.git && git remote set-branches origin v2.1.x-mainline-deployment && git fetch origin v2.1.x-mainline-deployment && git checkout -B v2.1.x-mainline-deployment --track origin/v2.1.x-mainline-deployment
```

Next, the packages. The configurator needs a new one, and only pnpm 9 and 10 can install them:

```bash
sudo npm install -g pnpm@9 && cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false
```

```bash
sudo systemctl restart ratos-configurator
```

Open the configurator in the browser and wait until it loads. With `force_logins: True` in Moonraker it takes your login from Fluidd or asks for one. The next command needs this.

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

This is RatOS's own update script; it brings the new Klipper. ✅ The last line says that the update completed successfully. It says so even if something is missing, so check that both files are there and point into `~/ratos-configurator`:

```bash
ls -l ~/klipper/klippy/extras/ratos.py ~/klipper/klippy/kinematics/ratos_hybrid_corexy.py
```

🛑 One is missing? Open the configurator in the browser and run the script again. Then check the version:

```bash
git -C ~/klipper describe --tags --long && git -C ~/klipper rev-parse HEAD
```

✅ `v0.14.0-7-g74a002d5` (maybe with one more character) and `74a002d5ceceb0c1e813b3d1e648cb29c364d07b`.

```bash
sudo systemctl restart moonraker
```

## 5. Flash every board

The new Klipper does not talk to the old firmware, and RatOS does not flash by itself here. Leave the SD card slot of the Octopus empty.

```bash
ratos flash
```

Between the boards Klipper starts and shows a protocol error. That is normal until all of them are done. "Attempting to recover" is a second try, not a failure.

🛑 "The device is there, but there is no sign that the firmware was written"? Flash that board once more.

Check that all boards came back:

```bash
ls -l /dev/RatOS/
```

✅ `btt-octopus-11`, `btt-ebb42-12-t0` and `btt-ebb42-12-t1`.

🛑 One is missing? See whether it waits in its bootloader:

```bash
lsusb -d 0483:df11
```

- **It lists a device:** flash that board with the DFU button on the hardware page of the configurator, one board at a time.
- **It lists nothing:** repeat `ratos flash` once, then flash the board as you did the first time.

**The Raspberry Pi** counts as a board too (`rpi`), and `ratos flash` includes it. Only if that failed, or if step 6 shows an old version for `rpi`, flash it by hand:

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

The first start takes longer, because Klipper compiles a part of itself.

✅ In Mainsail, *Machine* shows `v0.14.0-7-g…` for `mcu`, `toolboard_t0`, `toolboard_t1` and `rpi`.

🛑 Another version means that the board was not flashed: repeat step 5 for it.

🛑 Klipper crashes at the start with Fluidd open? The fork has a fix for that, so please keep `klippy.log`. Then close Fluidd and restart.

## 7. Install our Fluidd

Optional, and you can do it later. It is the official Fluidd plus the useful parts of RatOS's ([list](docs/fluidd-port.md)). Moonraker must be running.

```bash
ratos frontend fluidd
```

- **Your settings are saved** to a file first, and the command shows where. If anything fails, the old version comes back.
- **Still the old version in the browser?** Press RELOAD in the message "New content available". Ignore the command's advice to reload the page twice, and the lines from `wget` and `nginx`.
- **Another interface later:** [USAGE.md](USAGE.md#-another-web-interface).

> [!CAUTION]
> **Don't home or print yet.** Go through [TESTPLAN.md](TESTPLAN.md) from test 1.

## 🔄 What is different afterwards

- **Homing Z** prints two `probe at` lines.
- **Right after `G28 X`** the parked right carriage may limit the left one. With `safe_distance: 55` nothing changes.
- **`QUERY_ENDSTOPS`** says `stepper_x` instead of `x`.
- **`PID_CALIBRATE`** gives smaller values, down to about half, because Klipper corrected the calculation. Your saved values keep working.
- **Input shapers** of the EI types are defined differently. Measure again after the test plan, see [test 12](TESTPLAN.md#12-after-all-of-this-has-passed).
- **`PROBE` and `PROBE_ACCURACY`** print heights relative to the bed, not to the probe offset.
- **`LOAD_FILAMENT` and `UNLOAD_FILAMENT`** refuse to work in COPY and MIRROR. A filament change during such a print works as before.
- **The configurator** needs a login if Moonraker has `force_logins: True`. VAOC and Realtime Analysis now work with it.

## 🚫 What can undo the upgrade

- **"Recover" for Klipper** in Mainsail's update manager, soft or hard. It may bring stock Klipper back. If it did, run `ratos-update.sh` from step 4 again and check the version.
- **Updating Klipper by hand** with `git pull` in `~/klipper`.
- **"Rollback" for Fluidd** in the update manager, right after a switch. It can bring back the wrong version. Use `ratos frontend`.

## 🔮 Later

### Phase correction

Install this plugin only after the whole test plan, prints included. Otherwise you can't tell which change caused a problem. No flashing is needed.

```bash
cd ~ && git clone https://github.com/tetsu97/klipper-phase-correction.git && ./klipper-phase-correction/install.sh --version v0.17.0
```

**If your Moonraker asks for a login**, the installer cannot ask it whether the printer is idle. It stops with `the printer is busy` after the download. Make sure that nothing is printing, then skip that check. The plugin's web panel does not work with a login, so leave it out too:

```bash
~/klipper-phase-correction/install.sh --version v0.17.0 --force --no-panel
```

```bash
sudo systemctl restart moonraker
```

The installer asks for the sudo password and adds an entry to `moonraker.conf`. We tested with v0.17.0. Add to `printer.cfg`:

```ini
[phase_correction]
steppers: stepper_x, dual_carriage, stepper_y, stepper_y1
accel_chip: adxl345 toolboard_t0
accel_chip_dual_carriage: adxl345 toolboard_t1
calibration_margin: 40
link_budget: 0
```

`link_budget: 0` is there because RatOS names the board's port `/dev/btt-…`. The plugin does not see that it is USB, takes it for a slow serial port and would make the correction coarser while printing. If your board is really connected over UART or CAN, leave the line out.

```bash
sudo systemctl restart klipper
```

Before **every** calibration make the left toolhead active. With the right one the plugin stops with `Mode=MIRROR is not supported for carriage=0` before anything moves ([a fix for its author](phase-correction/ISSUE.md)).

```gcode
G28
T0
PHASE_CORRECTION_CALIBRATE
```

🛑 The plugin moves both carriages by itself, also against each other. Keep a hand on the power switch the first time. How to check and save the result is in the [plugin's guide](https://github.com/tetsu97/klipper-phase-correction/blob/main/docs/calibration.md).

### Beacon updates

We tested with Beacon `7c71e98` and `3ccd2e6`. RatOS doesn't pin its version, so for every later update:

1. Write down the current commit: `git -C ~/beacon rev-parse HEAD`.
2. Update Beacon alone, never together with Klipper and never before a print.
3. Repeat [test 6](TESTPLAN.md#6-z-homing) from its beginning, with a hand on the power switch.

### Later updates

The printer now follows our forks, so a new RatOS arrives only after somebody rebuilds them. Whoever does that:

1. Set the new commits in [fork.conf](fork.conf).
2. Run `./rebuild.sh`. It stops if a patch no longer applies or RatOS changed one of the patched files.
3. Delete `build/reference`, run `tests/run_all.sh`, and explain or fix every difference.
4. Publish the configurator as in [docs/web-build.md](docs/web-build.md). Push the Klipper branch from `build/fork/klipper`, together with Klipper's release tag: the version numbers above come from it. **Never remove an old Klipper commit from the fork**, keep it with a tag. A printer that has not updated yet still needs it.
5. On the printer, update through Mainsail as usual. If the Klipper commit changed, flash all boards again (step 5).

Klipper releases after v0.14.0 will need more work: `corexy_stepper_alloc`, which RatOS's kinematics use, is already gone on Klipper's master branch.
