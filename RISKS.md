# What is not verified, and why

Most checks were made offline: in Klipper's batch mode, which computes every step but has no motors, no endstops and no real probe, and in containers for the update scripts. What that leaves open is listed here.

Since 29 December 2026 one printer, a V-Core 4 500 IDEX, goes through the [test plan](TESTPLAN.md). It has passed tests 1 to 10, except that the Z offset in test 9 was not measured, and in test 11 it has printed one small cube with each toolhead, finished a two-colour print with 79 tool changes, and started a COPY print, which was cancelled on purpose while it was printing well. Pause and resume have not been tried. A MIRROR print was skipped: only the moves of test 5 have checked that mode. The results are in [docs/STATUS.md](docs/STATUS.md). One printer proves little for others, so the table stays complete.

**Seen twice in one day, cause unknown:** a print start stopped with `Communication timeout during homing` while the nozzle was touching the bed. The bed stopped and Klipper reported the error, as it should. The owner has seen the same error on the old Klipper too, but less often. Beacon's `trsync_timeout: 0.05` in `[beacon]` makes the start more tolerant of delays; one print has started with it so far, which does not show yet that it helps. If a board really is lost during contact, the bed moves a little longer before it stops.

## Not verifiable offline

| What | Why not | What could happen | Where it is tested |
|---|---|---|---|
| Real endstop triggers in X and Y homing | In batch mode the endstop triggers when the move ends | A carriage pushes against the frame | TESTPLAN 1 and 3 |
| Beacon stopping the bed | The probe is simulated. v0.14.0 homes Z on a different path than the old version (two ordinary probe attempts) | Nozzle hits the bed | TESTPLAN 6, first with a steel spatula |
| VAOC's nozzle switch (`Z_OFFSET_PROBE`) | The switch triggers at the end of the move in batch mode | Nozzle pushes on the switch | TESTPLAN 9 |
| Contact probing, true zero, nozzle expansion | No contact in the simulation, only the calculation is compared | First layer too high or too low | TESTPLAN 6, 7 and 11 |
| Direction of each motor | The step counts match the old stack, the wiring is not simulated | A carriage goes the wrong way | TESTPLAN 2 |
| Timing between boards | Step times of homing depend on the clock in batch mode, so only positions were compared there | `Timer too close`, lost steps | TESTPLAN 8 and 11 |
| New firmware on the boards | 48 of RatOS's 49 boards were compiled; the last one fails with the old Klipper too. The configurator's own code flashed simulated versions of the owner's four devices | A board does not enter its bootloader or does not answer. The old firmware can be flashed again | UPGRADE step 5 |
| Whether a board was really written | With patch 0013 RatOS reports success only if the tool says that the firmware was written. Tested with simulated boards; the real `dfu-util` was only read | A written board may be reported as failed: flash it again | UPGRADE step 6, versions |
| Load on the Raspberry Pi | Tests ran on a PC | `Timer too close` in long prints | TESTPLAN 11 |
| Adaptive heat soak | Needs live temperature drift. It is off in the owner's config | Wrong or endless soaking for those who use it | Not in the test plan |
| Resonance measurement results | No accelerometer. The motion was compared, and the way from made-up samples to the finished graphs, including the RatOS scripts that draw them | Different shaper recommendations. Klipper itself changed this test | TESTPLAN 12 |
| Phase correction itself | Needs motor angles and an accelerometer | Correction does not help or makes noise worse | After the test plan |
| Board version check on the configurator's hardware page | Fixed and run against simulated boards, not over real USB | Boards are shown as unresponsive | TESTPLAN 1 |
| Our build of the configurator's web app | It ran in a container on a PC with a stand-in for Moonraker, not on the Raspberry Pi's processor | The configurator does not start. Klipper is not affected | UPGRADE step 4 |
| Moonraker login in the configurator | Tried in Chrome on two Moonraker versions with a stand-in for Klipper | Pages stay empty or ask for a login again. Do not save settings then | TESTPLAN 9 |
| Our Fluidd, and switching with `ratos frontend` | Tried with a simulated printer and local copies of the releases; systemd was a stand-in | The page does not load. `ratos frontend mainsail` or the saved settings file helps | UPGRADE step 7 |
| VAOC camera page | Only the G-code side ran | Page does not work | TESTPLAN 9 |
| `ratos-update.sh`, Moonraker's updates | Only the Klipper migration script and the git commands of the guides were run | An update stops halfway; see ROLLBACK | UPGRADE steps 4 and 5 |

## Differences that were found and accepted

- **Range after `G28 X`.** The new Klipper applies `safe_distance` to the left carriage at once; the old one gave it the full range. It is the stricter side. No effect with `safe_distance: 55`.
- **Z positions after probing** differ by at most one Z step (0.0015 mm). The probe timing is different.
- **`RESTORE_DUAL_CARRIAGE_STATE MOVE=0`** loses a fraction of a step, a few microsteps at most until the next homing. That is how v0.14.0 does it. RatOS never uses `MOVE=0`.
- **`MEASURE_COREXY_BELT_TENSION` and `GENERATE_SHAPER_GRAPHS`** leave the toolhead .14 mm further along, because Klipper corrected the last deceleration of the test. For the same data, Klipper now recommends slightly different frequencies (.2 Hz in the test).
- **`GENERATE_RESONANCES`** ends up to 1 mm away from where the old version ended, because Klipper changed the sweep.
- **Console text:** see UPGRADE, "What is different afterwards".

- **Metal close to the Beacon coil while homing Z** is refused with another message than before. Klipper v0.14.0 itself does not refuse it, so the fork has one added check ([why](klipper/PROVENANCE.md)).

The rules the comparison applies are in [tests/accepted.json](tests/accepted.json).

## Known and not fixed

- **Boards with an STM32H723** run at 520 MHz instead of 400 with the new Klipper. That is Klipper's own change; the owner's printer has none.

Everything in the configurator that depends on Klipper is listed in [docs/configurator-audit.md](docs/configurator-audit.md).

## Other V-Core 4 and 4.1 models

All eighteen stock configs (V-Core 4 and 4.1; standard, Hybrid, IDEX; 300, 400, 500 mm) pass the same comparison. They are untested in every other sense: nobody has checked real machines, other boards, other probes than Beacon, or sensorless homing.

## Risks that stay

- **Beacon is not pinned**, by decision. An update can bring a version nobody tried with this port. See UPGRADE, "Beacon updates".
- **Three forks to maintain:** Klipper, the configurator and Fluidd. RatOS's and Fluidd's fixes arrive only after a rebuild.
- **The next Klipper release** removes functions RatOS's kinematics still use.
- **Klipper v0.14.0 fails to start in a completely clean git checkout.** A bug in Klipper itself. It does not happen on a printer, because the compiled helper and the RatOS modules are always there.

## The alternative that was not chosen: `generic_cartesian`

Klipper's newer `generic_cartesian` kinematics can describe this printer, and upstream works on IDEX there. It would remove the need for RatOS's own kinematics file. The cost:

- `printer.cfg` and `RatOS.cfg` would need new `[carriage]`, `[dual_carriage]` and `[stepper]` sections with formulas instead of `[stepper_x]` and `[stepper_y]`.
- RatOS's configurator generates these files, so its TypeScript generator and templates would have to change, and every later RatOS update with them.
- RatOS's modules and macros read `stepper_x` and `dual_carriage` settings by name. All of these places would have to change.
- Nothing could be compared one to one with the old stack any more, so homing and limits would have to be proven from scratch on the machine.

It becomes worth it if RatOS itself moves there.
