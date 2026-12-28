# Project status

Updated 2026-12-28. This page says what is going on and what waits for a decision. Details stay in the linked files.

## Work

| Topic | State | Where |
|---|---|---|
| Port to Klipper v0.14.0 | Done and checked offline. Both forks are pushed. Not on the printer yet | [UPGRADE.md](../UPGRADE.md), [RISKS.md](../RISKS.md) |
| Hardware tests | Not started, the owner's next step | [TESTPLAN.md](../TESTPLAN.md) |
| Phase correction | Waits until the printer passes the whole test plan | [UPGRADE.md](../UPGRADE.md) |
| RatOS bugs 1 to 5 | Fixed on local branches, offline tests pass. Nothing is pushed | Below |
| RatOS bug 6 | Found, not fixed | [PLAN.md](../PLAN.md), section 12 |
| Moonraker login in the configurator, VAOC and Realtime Analysis | Research done, nothing implemented. The login can be taken from Fluidd | [moonraker-auth.md](moonraker-auth.md) |
| Vanilla Fluidd compared with the RatOS fork | Research done, from code only. Vanilla is enough for printing with two toolheads | [fluidd-fork.md](fluidd-fork.md) |

## RatOS bug fixes

Each branch has one commit on top of `v2.1.x-development` (9a820c03) of Rat-OS/RatOS-configurator and no port changes. The branches exist only in the local clone, in the worktrees `upstream/bugs/1` to `5`. The tests in `tests/ratos_bugs` need those worktrees and the stacks `build/bug1` to `5`, so `tests/run_all.sh` does not run them.

| # | Branch | Commit | Pull request text |
|---|---|---|---|
| 1 | `fix/ratos-status-before-connect` | 22804712 | [text](upstream-prs/1-ratos-status-before-connect.md) |
| 2 | `fix/vaoc-led-setup-helper` | 100dcb2f | [text](upstream-prs/2-vaoc-led-setup-helper.md) |
| 3 | `fix/hybrid-corexy-config-error` | 5b94ea34 | [text](upstream-prs/3-hybrid-corexy-config-error.md) |
| 4 | `fix/vaoc-move-limit` | 6c13f4be | [text](upstream-prs/4-vaoc-move-limit.md) |
| 5 | `fix/vaoc-z-offset-toolhead-message` | 7b79e196 | [text](upstream-prs/5-vaoc-z-offset-toolhead-message.md) |

Bug 1 is already reported upstream as [issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152), open, with the same traceback. Its author offered to close it because the crash stopped appearing. No upstream reports were found for the other bugs.

How these become issues and pull requests: [WORKFLOW.md](WORKFLOW.md). The texts above were written before it and still lack the section on the use of AI.

## Decisions for the owner

1. Bug 2: the branch removes the unused `vaoc_led.py`. The alternative is to repair it, but RatOS would also have to register it again.
2. Which of the five fixes go upstream, and whether the agent may push `fix/...` branches to the fork. The rest of the workflow is agreed, see [WORKFLOW.md](WORKFLOW.md).
3. Which fixes also go into the ported configurator before the printer is upgraded. Bug 1 matters most. Without it, Klipper can still crash at startup with vanilla Fluidd open.
4. Whether to fix bug 6. It does not affect this printer.
5. Moonraker login: whether to start, and with which steps. Steps 1 (browser) and 2 (the configurator's own requests) belong together. Step 3 puts the configurator's own API behind the login; today anyone on the network can use it without one.
6. Vanilla Fluidd: whether to switch. Bug 1 has to be fixed on the printer first.
