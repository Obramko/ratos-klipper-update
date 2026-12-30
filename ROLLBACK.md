# ⏪ Going back to stock RatOS

**English** · [Українська](ROLLBACK.uk.md)

> [!NOTE]
> Nobody has done this on a real printer yet. Steps 2 and 3 were tested in a container: RatOS's own configurator starts again, and its script brings the old Klipper back.

**Where did you stop?**

| The last thing you did | What to do now |
|---|---|
| [UPGRADE.md](UPGRADE.md), steps 1 to 3 | Nothing was changed: `sudo systemctl start klipper` |
| Step 4, nothing flashed yet | Steps 2, 3 and 5 below. Step 4 is not needed, but does no harm |
| Step 5 or later | Steps 2 to 5 below |
| Phase correction installed | All steps below, **starting with step 1** |
| SSH or the configurator no longer works | Write back the SD card image, then step 4 below |

Before you start, move the carriages apart and the bed down. Run the commands over SSH as `pi`.

## 1. Remove phase correction, if installed

The old Klipper does not start with it. Delete the `[phase_correction]` section from `printer.cfg`. If you calibrated with `PHASE_CORRECTION_CALIBRATE_LUT`, also delete the lines it added: `driver_MSLUT*`, `driver_W*`, `driver_X*` and `driver_START_SIN*`. Then:

```bash
~/klipper-phase-correction/install.sh -u
```

If it stops with `the printer is busy` because Moonraker asks for a login, make sure that nothing is printing and use this instead:

```bash
~/klipper-phase-correction/install.sh -u --force
```

```bash
sudo systemctl restart moonraker
```

## 2. Switch the configurator back

**First the web interface,** because only our `ratos` command can bring the old one back. Skip this if you never ran `ratos frontend fluidd`. For RatOS's Fluidd:

```bash
ratos frontend fluidd-experimental
```

For Mainsail it is `ratos frontend mainsail`. If the dashboard looks wrong afterwards, restore the newest `fluidd-settings-….json` in Fluidd under Settings > General. Don't use the Rollback button of the update manager: it can bring back the wrong version.

**Then the configurator:**

```bash
sudo systemctl stop klipper
```

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Rat-OS/RatOS-configurator.git && git remote set-branches origin '*' && git fetch origin && git checkout v2.1.x-deployment-2
```

```bash
sudo npm install -g pnpm@9 && cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false
```

```bash
sudo systemctl restart ratos-configurator
```

✅ The configurator loads in the browser. Wait for that before you go on.

> [!NOTE]
> **On a 64-bit system** the next update of stock RatOS can stop the configurator. This is a bug in RatOS and happens without our fork too; the [repair](docs/web-build.md#the-pnpm-problem) is one command. RatOS's image for the Raspberry Pi is 32-bit and not affected.

## 3. Let RatOS put its Klipper back

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

🛑 It refuses because of local changes? Look at them with `git -C ~/klipper status` first.

Both files must be there and point into `~/ratos-configurator`:

```bash
ls -l ~/klipper/klippy/extras/ratos.py ~/klipper/klippy/kinematics/ratos_hybrid_corexy.py
```

🛑 One is missing? Open the configurator in the browser and run the script again.

```bash
git -C ~/klipper rev-parse HEAD
```

✅ `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da`, unless RatOS has released something newer.

```bash
sudo systemctl restart moonraker
```

## 4. Flash every board with the old firmware

```bash
ratos flash
```

Check the boards, and if needed flash the Raspberry Pi by hand, as in [step 5 of UPGRADE.md](UPGRADE.md#5-flash-every-board). The commands are the same: they build whatever version is in `~/klipper`.

## 5. Configuration

The upgrade did not change `printer.cfg`. Only if you saved a mesh, offsets or shaper values on the new version and want the old ones back:

```bash
cp -a ~/printer_data/config/printer.cfg ~/printer_data/config/printer.cfg.port && cp ~/before-port/config/printer.cfg ~/printer_data/config/printer.cfg
```

The same works for `ratos-variables.cfg`, which holds the VAOC offsets.

```bash
sudo systemctl start klipper
```

✅ *Machine* in Mainsail shows `v0.12.0-402-g2817b348` for all boards.

Then home with a hand on the power switch. [Tests 3 and 6](TESTPLAN.md) are useful here too.

## Only Beacon

To return to the Beacon version you recorded before the upgrade, first look for local changes:

```bash
git -C ~/beacon status --short --untracked-files=no
```

✅ It lists nothing? Then:

```bash
git -C ~/beacon reset --hard "$(cat ~/before-port/beacon-commit)" && sudo systemctl restart klipper
```

Mainsail will offer the update again; don't install it. If the newer version also updated the firmware of the probe, that firmware stays. Repeat [test 6](TESTPLAN.md#6-z-homing).
