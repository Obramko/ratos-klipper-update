# Project status

Updated 2026-12-28. This page says what is going on and what waits for a decision. Details stay in the linked files.

## Work

| Topic | State | Who | Where |
|---|---|---|---|
| Port to Klipper v0.14.0 | Checked offline, not on the printer. The published forks are older than this repository | Coordinator | [UPGRADE.md](../UPGRADE.md), [RISKS.md](../RISKS.md) |
| RatOS bug 1, crash at startup | In the port as patch 0010, whole test suite passed. The comment for issue 152 and the pull request text are ready, but wait until the fork runs on the printer | Coordinator | [Comment](upstream-prs/1-comment-issue-152.md), [pull request](upstream-prs/1-ratos-status-before-connect.md) |
| Moonraker login | Written and reviewed. Part of the joint build. Not on the printer | Coordinator | [moonraker-auth.md](moonraker-auth.md) |
| Fluidd fork | Written and reviewed: branch `ratos/v1.39.0`, 27 commits, with the header logo and the theme for new installations. The repository `Obramko/fluidd` and the first release are made together with the joint build | Coordinator | [fluidd-port.md](fluidd-port.md) |
| Everything else in the configurator that depends on the old Klipper, and flashing boards | Done: two fixes (patches 0011 and 0012), flashing works on simulated boards, the whole test suite passed | Coordinator | [configurator-audit.md](configurator-audit.md) |
| RatOS reports a failed flash as successful, and leaves Klipper stopped when the board is not found | Fixed as patches 0013 and 0014, tested with simulated boards. Texts for RatOS wait for the printer | Coordinator | [Text 1](upstream-prs/flash-1-false-success.md), [text 2](upstream-prs/flash-2-klipper-stopped.md) |
| RatOS's filament macros accept copy and mirror mode | Fixed for loading and unloading as patch 0015. `COLD_PULL` stays as RatOS has it, on purpose (owner, 2026-12-28) | Session `fluidd-fork` | [fluidd-port.md](fluidd-port.md) |
| `ratos frontend` with a choice of Fluidd: ours, vanilla or RatOS's fork | Written and reviewed, only in our fork. Part of the joint build | Coordinator | [cli-fluidd.md](cli-fluidd.md) |
| Our own build of the configurator's web app, with the shaper formulas of the new Klipper | Works in a container. Updates also need pnpm kept at version 9, which is a RatOS bug | Session `configurator-klipper` | [web-build.md](web-build.md) |
| One build and one upgrade with everything, guides and test plan | Guides are updated for it. The build and its tests are running. **Do not upgrade the printer before it is published** | Session `configurator-klipper` | [UPGRADE.md](../UPGRADE.md) |
| README in English and Ukrainian | Draft written, waits for the owner's opinion and the final upgrade steps | Coordinator | Below |
| UPGRADE, ROLLBACK and TESTPLAN in Ukrainian | Written for the current state; both languages change with the joint build | Coordinator | [UPGRADE.uk.md](../UPGRADE.uk.md) |
| Hardware tests | After the upgrade | Owner | [TESTPLAN.md](../TESTPLAN.md) |
| Phase correction | After the whole test plan | Owner | [UPGRADE.md](../UPGRADE.md) |
| Switching between Klipper and Kalico | Idea for a late stage, perhaps through the `ratos` command | Not started | |
| RatOS bugs 2 to 6 | Not being fixed | | [dropped-fixes](dropped-fixes/README.md) |

Everything goes to the printer in one upgrade: Klipper, the configurator with the login, and Fluidd.

## Realtime Analysis and the EI shapers

The web app has its own copy of Klipper's shaper formulas, and Klipper changed those of `ei`, `2hump_ei` and `3hump_ei`. To be fixed together with the first build of the web app, which the login needs anyway.

## RatOS bug 1

Branch `fix/ratos-status-before-connect`, commit 22804712, on top of `v2.1.x-development` (9a820c03) without port changes. It is only in the local clone, worktree `upstream/bugs/1`. The tests in `tests/ratos_bugs` need the worktrees `upstream/bugs/1` to `5` and the stacks `build/bug1` to `5`, so `tests/run_all.sh` does not run them.

It is already reported upstream as [issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152), open, with the same traceback. Its author offered to close it because the crash stopped appearing. So: a comment there, then the pull request. The owner submits both, after the fork has run on the printer. Before that, both texts get what was seen there.

## Moonraker login

Two branches from upstream without port changes: the first with steps 1 and 2 of the research, the second on top of it with step 3. Our fork gets both at once; RatOS is offered them one after the other. The work changes the web app, so our fork will carry its own build of it instead of RatOS's.

Step 3 is an improvement, not the fix of a security hole (owner, 2026-12-28): RatOS assumes a trusted local network without logins. So no private message is needed, and the fork can be published in the normal order.

## Fluidd fork

The owner's `printer.cfg` has `variable_spool_id` in both tool macros, so the old fork's failure to save a spool on Klipper v0.14.0 does concern this printer. The two panels that do nothing (toolhead remapping and spool joining) are the first candidates to leave out.

Bugs of the RatOS fork in the features we carry over are fixed as separate commits on top (owner, 2026-12-28). Which of them are reported is decided when the list is ready. Rat-OS/fluidd has issues switched off, so there it can only be a pull request; vanilla Fluidd accepts issues.

## Public forks

Others should be able to install without building anything. Each fork is public and built by the scripts here: `Obramko/klipper` and `Obramko/RatOS-configurator` exist, `Obramko/fluidd` is created when its branch is ready. The published versions do not have the version check fix, the bug 1 fix and the login yet, so nobody should install them before the joint build.

## README

To be rewritten in English and Ukrainian: friendly, with emoji. It has to say:

- the purpose: RatOS on a current Klipper. Phase correction was only the trigger, not the goal;
- every change compared with upstream, each with links to its issue and pull request and their state;
- how to move from stock RatOS to this and back.

When something is merged upstream, its state is updated there.
