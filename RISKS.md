# ⚠️ What is not verified

**English** · [Українська](RISKS.uk.md)

Most checks were made on a PC: Klipper computed every step, but there were no motors, no endstops and no real probe. This page lists what that leaves open and which test covers it.

**One printer so far.** Since 29 December 2026 my V-Core 4 500 IDEX goes through the [test plan](TESTPLAN.md). Not tried on it yet: a MIRROR print, pause and resume, and the Z offset in VAOC. The [results](docs/STATUS.md) say little about other printers, so the tables below stay complete.

## 💥 What could damage the printer

| What could happen | Why it is open | Test |
|---|---|---|
| A carriage pushes against the frame | In the simulation an endstop always triggers exactly where it should | [1](TESTPLAN.md#1-the-software-starts-nothing-moves), [3](TESTPLAN.md#3-x-and-y-homing-at-reduced-current-and-speed) |
| A carriage goes the wrong way | The steps match the old Klipper, but the wiring is not simulated | [2](TESTPLAN.md#2-every-motor-turns-one-at-a-time) |
| The nozzle hits the bed | Beacon was simulated, and the new Klipper homes Z in another way, with two attempts | [6](TESTPLAN.md#6-z-homing), first with a steel spatula |
| The nozzle pushes on VAOC's switch | The switch was simulated | [9](TESTPLAN.md#9-vaoc) |

## 🖨️ What could spoil or stop a print

| What could happen | Why it is open | Test |
|---|---|---|
| First layer too high or too low | The calculation was compared, but nothing was touched | [6](TESTPLAN.md#6-z-homing), [7](TESTPLAN.md#7-bed-mesh), [11](TESTPLAN.md#11-first-prints) |
| `Timer too close` or lost steps | The timing between real boards and the load on the Raspberry Pi can't be tested on a PC | [8](TESTPLAN.md#8-ratos-macros), [11](TESTPLAN.md#11-first-prints) |
| Other shaper recommendations | There was no accelerometer, and Klipper changed this measurement | [12](TESTPLAN.md#12-after-all-of-this-has-passed) |
| Phase correction doesn't help or makes more noise | It needs real motors and an accelerometer | After the test plan |
| Beacon's adaptive heat soak takes the wrong time or never ends | It needs real temperature drift, and I don't use it | None |

**A print start can stop with `Communication timeout during homing`.** I saw this twice in one day, while the nozzle was touching the bed. The bed stopped and Klipper reported the error, as it should. The cause is not known; the old Klipper did it too, but less often. `trsync_timeout: 0.05` in `[beacon]` allows longer delays. Whether that helps is not known yet, and if a board really is lost during contact, the bed moves a little longer before it stops.

## 🔌 What could stop the upgrade or a page

All of this went well on my printer. The reasons below are about the checks before that, and still count for other printers.

| What could happen | Why it is open | Test |
|---|---|---|
| A board does not come back after flashing. The old firmware can be flashed again | Only simulated boards were flashed. 48 of RatOS's 49 boards compile, and the last one fails with the old Klipper too | [UPGRADE, step 5](UPGRADE.md#5-flash-every-board) |
| A flashed board is reported as failed. Flash it again | The real `dfu-util` was not run | [UPGRADE, step 6](UPGRADE.md#6-start-and-check) |
| An update stops halfway. [ROLLBACK.md](ROLLBACK.md) helps | Only parts of RatOS's update were run, in a container | [UPGRADE, step 4](UPGRADE.md#4-switch-the-configurator-to-the-fork) |
| The configurator does not start. Klipper is not affected | It ran on a PC, not on the Raspberry Pi's processor | [UPGRADE, step 4](UPGRADE.md#4-switch-the-configurator-to-the-fork) |
| The hardware page calls boards unresponsive | It was tried with simulated boards, not over real USB | [1](TESTPLAN.md#1-the-software-starts-nothing-moves) |
| Pages stay empty or ask for a login again. Don't save settings then | The login was tried without a real Klipper | [9](TESTPLAN.md#9-vaoc) |
| The VAOC page does not work | Only its G-code was run | [9](TESTPLAN.md#9-vaoc) |
| Fluidd does not load. `ratos frontend mainsail` helps | It was tried with a simulated printer | [UPGRADE, step 7](UPGRADE.md#7-install-our-fluidd) |

## 🔁 Small differences we accepted

- **Right after `G28 X`** `safe_distance` already limits the left carriage. The old Klipper gave it the full range. With `safe_distance: 55` nothing changes.
- **Z after probing** differs by at most one step, 0.0015 mm.
- **`MEASURE_COREXY_BELT_TENSION` and `GENERATE_SHAPER_GRAPHS`** leave the toolhead 0.14 mm further along. For the same data Klipper recommends slightly different frequencies, by 0.2 Hz in our test.
- **`GENERATE_RESONANCES`** ends up to 1 mm away from where it used to.
- **`RESTORE_DUAL_CARRIAGE_STATE MOVE=0`** loses a few microsteps at most until the next homing. RatOS never uses `MOVE=0`.
- **Metal close to Beacon while homing Z** is refused with another message. This check is our addition, because the new Klipper does not refuse it ([why](klipper/PROVENANCE.md)).
- **Boards with an STM32H723** run at 520 MHz instead of 400. That is Klipper's own change.
- **Console messages:** see [UPGRADE.md](UPGRADE.md#-what-is-different-afterwards).

The exact rules of the comparison are in [tests/accepted.json](tests/accepted.json), and everything in the configurator that depends on Klipper is in [docs/configurator-audit.md](docs/configurator-audit.md).

## 🧩 Other V-Core 4 and 4.1 models

All eighteen stock configs (V-Core 4 and 4.1; standard, Hybrid, IDEX; 300, 400, 500 mm) pass the same comparison. Nobody has tried real machines, other boards, other probes than Beacon, or sensorless homing.

## ⏳ Risks that stay

- **Beacon is not pinned.** An update can bring a version nobody tried with this project: [what to do](UPGRADE.md#beacon-updates).
- **Three forks to maintain:** Klipper, the configurator and Fluidd. Fixes from RatOS and Fluidd arrive only after a rebuild.
- **The next Klipper release** removes functions that RatOS's kinematics still use.
- **Klipper v0.14.0 does not start in a completely clean git checkout.** This is a bug in Klipper. It does not happen on a printer.
