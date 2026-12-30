# Project status

Updated 2026-12-30. This page says what is going on and what waits for a decision. Details stay in the linked files.

## Plan for 2026-12-30

1. ~~Report the bugs to RatOS as issues.~~ Done on 2026-12-29: [comment on issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152#issuecomment-8189392565), [issue 161](https://github.com/Rat-OS/RatOS-configurator/issues/161). Pull requests wait.
2. Reply to the RatOS developers.
3. Test 12: Realtime Analysis draws, and the input shapers were measured on both toolheads in single, copy and mirror mode (owner, 2026-12-30). With the old MZV values about 5 % of the vibrations are left at most, estimated from the graphs, so the advice is to keep them. On Y the new Klipper mostly recommends EI types instead, which allow much less acceleration. The 32 Hz peak of T1 on Y is larger than in May; the belts are worth a check. Next: phase correction.
4. ~~Ask the owner's print farm manager, a separate project, how it reacts to the new spool changes.~~ Done on 2026-12-30: nothing there blocks the next build, see [spoolman.md](spoolman.md#with-the-owners-print-farm-manager).

## Work

| Topic | State | Who | Where |
|---|---|---|---|
| Port to Klipper v0.14.0 | Published on 2026-12-28. Runs on the owner's printer since 2026-12-29, tests in progress | Coordinator | [UPGRADE.md](../UPGRADE.md), [RISKS.md](../RISKS.md) |
| RatOS bug 1, crash at startup | In the port as patch 0010, whole test suite passed. [Commented on issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152#issuecomment-8189392565) on 2026-12-29. The owner has seen the crash with vanilla Fluidd only, not with RatOS's fork of it or with Mainsail. The pull request waits until RatOS wants one | Coordinator | [Comment](upstream-prs/1-comment-issue-152.md), [pull request](upstream-prs/1-ratos-status-before-connect.md) |
| Moonraker login | Published with the joint build. On the printer since 2026-12-29, the VAOC page works with it | Coordinator | [moonraker-auth.md](moonraker-auth.md) |
| Fluidd fork | Published: [Obramko/fluidd](https://github.com/Obramko/fluidd), release `v1.39.0-ratos.1`. On the printer since 2026-12-29 | Coordinator | [fluidd-port.md](fluidd-port.md) |
| Everything else in the configurator that depends on the old Klipper, and flashing boards | Done: two fixes (patches 0011 and 0012), flashing works on simulated boards, the whole test suite passed | Coordinator | [configurator-audit.md](configurator-audit.md) |
| RatOS reports a failed flash as successful, and leaves Klipper stopped when the board is not found | Fixed as patches 0013 and 0014, tested with simulated boards. The first is reported as [issue 161](https://github.com/Rat-OS/RatOS-configurator/issues/161) since 2026-12-29, with a way to reproduce it that writes nothing to a board; the earlier way, a fake `dfu-util`, would not work on a real board, which stays in DFU mode. The second waits | Coordinator | [Issue text](upstream-prs/flash-issue.md), [text 1](upstream-prs/flash-1-false-success.md), [text 2](upstream-prs/flash-2-klipper-stopped.md) |
| RatOS's filament macros accept copy and mirror mode | Fixed for loading and unloading as patch 0015, text for RatOS waits for the printer. `COLD_PULL` stays as RatOS has it, on purpose (owner, 2026-12-28) | Coordinator | [Text](upstream-prs/filament-copy-mode.md) |
| `ratos frontend` with a choice of Fluidd: ours, vanilla or RatOS's fork | Published with the joint build, only in our fork. Works with the real releases, in a container. It prints output of `wget` and `nginx`, and its advice to reload the page twice is wrong. Fixed in `57a534fe`, which is not in the published build `a3ea9e31` but comes with the next one | Coordinator | [cli-fluidd.md](cli-fluidd.md) |
| Our own build of the configurator's web app, with the shaper formulas of the new Klipper | Published. Patch 0016 keeps pnpm at version 9; without it RatOS's updates stop the web app on 64-bit systems. The owner's printer is 32-bit and not affected. Not offered to RatOS (owner, 2026-12-28) | Coordinator | [web-build.md](web-build.md) |
| One build and one upgrade with everything, guides and test plan | Done: configurator `a3ea9e31`, Klipper `74a002d5`, Fluidd `v1.39.0-ratos.1`. All tests passed with the printer's Beacon and with the newest one | Done on 2026-12-29 | [UPGRADE.md](../UPGRADE.md) |
| README in English and Ukrainian | Done, approved by the owner on 2026-12-28 | Coordinator | [README.md](../README.md), [README.uk.md](../README.uk.md) |
| Guides in English and Ukrainian | UPGRADE, TESTPLAN, ROLLBACK and RISKS rewritten to be shorter and clearer on 2026-12-29, with the same commands. New: USAGE, how to use the new features. Its first two features are not in the published build yet | Coordinator | [UPGRADE](../UPGRADE.md), [TESTPLAN](../TESTPLAN.md), [ROLLBACK](../ROLLBACK.md), [RISKS](../RISKS.md), [USAGE](../USAGE.md) |
| Hardware tests | Started on 2026-12-29. The owner's printer runs the fork: the switch, the migration and `ratos flash` went through, all four boards and Klipper report `v0.14.0-7-g74a002d5c`, and Klipper starts without errors. Tests 1 and 2 passed. Test 3: on the first run the gantry shook on RatOS's fast move to the middle after homing Y (600 mm/s at half current). The plan lowered the current but not the speed; with the speed lowered too, X and Y homed twice to the same positions. Test 4 passed: both moves into `safe_distance` were refused with `Move out of range` and nothing moved, and the log shows it. Test 5 passed: COPY and MIRROR move as they should, and the two forbidden commands were refused. Test 6 passed: Beacon stopped the bed for a steel spatula and at about 2 mm from the nozzle (1.974 and 1.978 mm), `PROBE_ACCURACY` ranges 0.0095 and 0.0069 mm, `Z_TILT_ADJUST` converged from 0.165 to 0.008 mm in two rounds, the first nozzle contact read -0.034 mm. Test 7 passed: the full cold mesh has the shape of the one from March (median difference 0.034 mm, mean 0.017 mm, no shift by 2 mm). The largest difference, 0.18 mm, is one corner point that stands out in the old mesh, not in the new one. Test 8 passed, first slowly, then after a restart at full current and speed: the move to the middle that had shaken the gantry in test 3 was fine, which confirms that the half current was the cause. After that restart Klipper reached Beacon only on its second try; the old Klipper did the same with a toolboard. Test 9: the VAOC page works with the Moonraker login, and camera, moves and saving work. The right toolhead's X offset went from 0.101 to -0.474 mm, and to -0.402 mm in a second calibration after a new homing; Y stayed within 0.03 mm. The cause is not known: offline both stacks home the right carriage to the same step, also when the motors overrun the switch, and the owner has seen such shifts before and suspects the belts. The Z offset has not been measured again yet. Test 10 passed: each extruder turns for its toolhead, both turn in COPY, and `LOAD_FILAMENT` is refused there. Test 11: the first start of a cube on the left toolhead stopped before the first layer with `Communication timeout during homing`, at the fourth of the nozzle contacts that set Z=0. One board's answer came later than the 25 ms Klipper allows, the same limit as before. The owner has seen this error at random on the old Klipper too, but less often. The cause is not known. It came back at 12:22 at the start of a COPY print, right after the left hotend had reached its probing temperature, and this time nobody was reading the log over the network. The next start of the same COPY print went through; both toolheads were printing without errors when the owner cancelled it on purpose, and cancelling and parking in copy mode worked. The MIRROR print is skipped (owner, 2026-12-29): the mirrored moves passed test 5, but no print has used them. As a workaround, not a fix, `[beacon] trsync_timeout: 0.05` (25 ms is the default) was then added to the owner's `printer.cfg`; in the simulation it changes no motion. The next start on the printer, of a two-colour print, went through with it; one good start does not show that it helps. That print ran to the end in 80 minutes with 79 tool changes, those of the start included: no errors in the log, no data lost to any board, the right toolhead's offsets put on and taken off every time, and both hotends within about 1 °C of their targets. The owner looked at the finished part and is happy with it. Pause and resume have not been tried. An unproven lead: the VAOC camera streams 1080p over the same USB bus as the boards all the time, even when nobody watches it. At that time this computer was reading the printer's 10 MB log and camera every few seconds, and a second start without that printed the 20 mm cube to the end without errors in the log. It has to be watched over the next prints. The same cube with the right toolhead was printed too, and the start went through at once. Measured by the owner: left (PLA) 19.92 x 19.93 mm, 20.11 mm high; right (silk PLA) 19.80 x 19.77 mm, 20.12 mm high. X and Y are off by the same amount in each cube, and the equal heights mean that the two nozzles agree in Z. The right toolhead's print file, played offline on both stacks from start to end, gives the same heater commands and the same motor positions within one step after every layer | Owner | [TESTPLAN.md](../TESTPLAN.md) |
| Phase correction | Planned for 2026-12-30, test 12 is measured, so it is next | Owner | [UPGRADE.md](../UPGRADE.md#phase-correction) |
| Spoolman with two toolheads | Written on 2026-12-29: a user hook for tool changes (patch 0017) and a Moonraker component that counts both spools in copy and mirror mode (patch 0018). Tested offline, not on the printer, not in the published build. The hook and a change to RatOS's documentation are offered to RatOS after its move to Kalico (owner, 2026-12-29) | Coordinator: next build | [spoolman.md](spoolman.md) |
| Fluidd: a spool for each toolhead before a print | Written on 2026-12-30, only for IDEX: commits `c174d473`, `efbad74d` and `31ee3150` on the local branch `ratos/v1.39.0`, not pushed. All 979 unit tests pass, tried with simulated printers with and without IDEX. Not on the printer, no real Spoolman | Coordinator: next build | [spoolman.md](spoolman.md#the-dialog-before-a-print) |
| Switching between Klipper and Kalico | Idea for a late stage, perhaps through the `ratos` command | Not started | |
| RatOS bugs 2 to 6 | Not being fixed | | [dropped-fixes](dropped-fixes/README.md) |

Everything goes to the printer in one upgrade: Klipper, the configurator with the login, and Fluidd.

## Realtime Analysis and the EI shapers

The web app has its own copy of Klipper's shaper formulas, and Klipper changed those of `ei`, `2hump_ei` and `3hump_ei`. Fixed in the joint build.

## RatOS bug 1

Branch `fix/ratos-status-before-connect`, commit 22804712, on top of `v2.1.x-development` (9a820c03) without port changes. It is only in the local clone, worktree `upstream/bugs/1`. The tests in `tests/ratos_bugs` need the worktrees `upstream/bugs/1` to `5` and the stacks `build/bug1` to `5`, so `tests/run_all.sh` does not run them.

It is already reported upstream as [issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152), open, with the same traceback. Its author offered to close it because the crash stopped appearing. So: a comment there (posted on 2026-12-29), then the pull request, if RatOS wants one.

## Moonraker login

Two branches from upstream without port changes: the first with steps 1 and 2 of the research, the second on top of it with step 3. Our fork gets both at once; RatOS is offered them one after the other. The work changes the web app, so our fork will carry its own build of it instead of RatOS's.

Step 3 is an improvement, not the fix of a security hole (owner, 2026-12-28): RatOS assumes a trusted local network without logins. So no private message is needed, and the fork can be published in the normal order.

## Fluidd fork

The owner's `printer.cfg` has `variable_spool_id` in both tool macros, so the old fork's failure to save a spool on Klipper v0.14.0 does concern this printer. The two panels that do nothing (toolhead remapping and spool joining) are the first candidates to leave out.

Bugs of the RatOS fork in the features we carry over are fixed as separate commits on top (owner, 2026-12-28). Which of them are reported is decided when the list is ready. Rat-OS/fluidd has issues switched off, so there it can only be a pull request; vanilla Fluidd accepts issues.

## Public forks

Others should be able to install without building anything. Each fork is public and built by the scripts here: `Obramko/klipper`, `Obramko/RatOS-configurator` and `Obramko/fluidd`. All three hold the joint build of 2026-12-28.

## README

When an issue or pull request is opened or merged upstream, its state is updated in both languages.
