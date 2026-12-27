# Project status

Updated 2026-12-27. This page says what is going on and what waits for a decision. Details stay in the linked files.

## Work

| Topic | State | Where |
|---|---|---|
| Port to Klipper v0.14.0 | Done and checked offline. Both forks are pushed. Not on the printer yet | [UPGRADE.md](../UPGRADE.md), [RISKS.md](../RISKS.md) |
| Hardware tests | Not started, the owner's next step | [TESTPLAN.md](../TESTPLAN.md) |
| Phase correction | Waits until the printer passes the whole test plan | [UPGRADE.md](../UPGRADE.md) |
| RatOS bugs 1 to 5 | Fixed on local branches, offline tests pass. Nothing is pushed | Below |
| RatOS bug 6 | Found, not fixed | [PLAN.md](../PLAN.md), section 12 |
| Moonraker login in the configurator, VAOC and Realtime Analysis | Research in progress | `moonraker-auth.md`, to come |
| Vanilla Fluidd compared with the RatOS fork | Research in progress | `fluidd-fork.md`, to come |

## RatOS bug fixes

Each branch has one commit on top of `v2.1.x-development` (9a820c03) of Rat-OS/RatOS-configurator and no port changes. The branches exist only in the local clone, in the worktrees `upstream/bugs/1` to `5`. The tests in `tests/ratos_bugs` need those worktrees and the stacks `build/bug1` to `5`, so `tests/run_all.sh` does not run them.

| # | Branch | Commit | Pull request text |
|---|---|---|---|
| 1 | `fix/ratos-status-before-connect` | 53bd17e2 | [text](upstream-prs/1-ratos-status-before-connect.md) |
| 2 | `fix/vaoc-led-setup-helper` | 524f9db7 | [text](upstream-prs/2-vaoc-led-setup-helper.md) |
| 3 | `fix/hybrid-corexy-config-error` | c5e5314f | [text](upstream-prs/3-hybrid-corexy-config-error.md) |
| 4 | `fix/vaoc-move-limit` | 33988293 | [text](upstream-prs/4-vaoc-move-limit.md) |
| 5 | `fix/vaoc-z-offset-toolhead-message` | cbe018f6 | [text](upstream-prs/5-vaoc-z-offset-toolhead-message.md) |

## Decisions for the owner

1. Bug 2: the branch removes the unused `vaoc_led.py`. The alternative is to repair it, but RatOS would also have to register it again.
2. Pushing the five branches and opening the pull requests. Check first which email address the commits should carry, because it becomes public upstream.
3. Whether the fix for bug 1 also goes into the ported configurator before the printer is upgraded. Without it, Klipper can still crash at startup with vanilla Fluidd open.
4. Whether to fix bug 6. It does not affect this printer.
