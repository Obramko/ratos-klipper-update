# Going back to stock RatOS

**English** · [Українська](ROLLBACK.uk.md)

Not tested on a real printer. The Klipper part (step 3) was tested in a container: RatOS's own script takes the fork back to its pinned commit.

**Where are you?**

| You stopped after | Do |
|---|---|
| [UPGRADE.md](UPGRADE.md) steps 1 to 3 | Nothing was changed: `sudo systemctl start klipper` |
| Step 4 (configurator switched), nothing flashed yet | Steps 2, 3 and 5 below. Flashing (step 4) is not needed, but does no harm |
| Step 5 or later | All steps below |
| Phase correction installed | All steps below, **starting with step 1** |
| SSH or the configurator no longer works | Write back the SD card image, then step 4 below |

Before you start, move the carriages apart and the bed down. Run the commands over SSH as `pi`.

## 1. Remove phase correction, if installed

The old Klipper does not start with it. Delete the `[phase_correction]` section from `printer.cfg`. If you calibrated with `PHASE_CORRECTION_CALIBRATE_LUT`, also delete the `driver_MSLUT*`, `driver_W*`, `driver_X*` and `driver_START_SIN*` lines it added. Then:

```bash
~/klipper-phase-correction/install.sh -u
```

## 2. Switch the configurator back

```bash
sudo systemctl stop klipper
```

```bash
cd ~/ratos-configurator && git remote set-url origin https://github.com/Rat-OS/RatOS-configurator.git && git remote set-branches origin '*' && git fetch origin && git checkout v2.1.x-deployment-2
```

```bash
sudo systemctl restart ratos-configurator
```

Wait until the configurator loads in the browser.

## 3. Let RatOS put its Klipper back

```bash
sudo ~/ratos-configurator/configuration/scripts/ratos-update.sh
```

```bash
git -C ~/klipper rev-parse HEAD
```

Expected: `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da`, unless RatOS has released something newer. If the script refuses because of local changes, look at them with `git -C ~/klipper status` first.

```bash
sudo systemctl restart moonraker
```

## 4. Flash every board with the old firmware

```bash
ratos flash
```

Then the Raspberry Pi itself, as in [UPGRADE.md](UPGRADE.md#5-flash-every-board), step 5. The commands are the same: they build whatever version is in `~/klipper`.

## 5. Configuration

`printer.cfg` was not changed by the port. If you saved a mesh, offsets or shaper values while on the new version and want the old ones:

```bash
cp -a ~/printer_data/config/printer.cfg ~/printer_data/config/printer.cfg.port && cp ~/before-port/config/printer.cfg ~/printer_data/config/printer.cfg
```

The same works for `ratos-variables.cfg`, which holds the VAOC offsets.

```bash
sudo systemctl start klipper
```

Check that *Machine* in Mainsail shows `v0.12.0-402-g2817b348` for all boards. Then home with a hand on the power switch: tests 3 and 6 of [TESTPLAN.md](TESTPLAN.md) are useful here too.

## Only Beacon

To return to the Beacon version you recorded before the upgrade:

```bash
git -C ~/beacon status --short --untracked-files=no
```

If this lists nothing:

```bash
git -C ~/beacon reset --hard "$(cat ~/before-port/beacon-commit)" && sudo systemctl restart klipper
```

Mainsail will offer the update again; do not install it. If the newer version had also updated the firmware of the probe, that firmware stays. Repeat test 6 of the test plan.
