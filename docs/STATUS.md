# Project status

Updated 2026-12-28. This page says what is going on and what waits for a decision. Details stay in the linked files.

## Work

| Topic | State | Where |
|---|---|---|
| Port to Klipper v0.14.0 | Done and checked offline. Both forks are pushed. Not on the printer yet: the upgrade waits for the fix of bug 1 and the Moonraker login | [UPGRADE.md](../UPGRADE.md), [RISKS.md](../RISKS.md) |
| Hardware tests | Not started, follow the upgrade | [TESTPLAN.md](../TESTPLAN.md) |
| Phase correction | Waits until the printer passes the whole test plan | [UPGRADE.md](../UPGRADE.md) |
| RatOS bug 1 | Goes upstream and into the port. Fixed on a local branch, not in the port yet, not pushed | Below |
| RatOS bugs 2 to 6 | Dropped by the owner on 2026-12-28: neither fixed in the port nor reported | [PLAN.md](../PLAN.md), section 12 |
| Moonraker login in the configurator, VAOC and Realtime Analysis | All three steps accepted on 2026-12-28: browser, server, and a login for the configurator's own API. Not started. Goes to the printer together with the Klipper upgrade | [moonraker-auth.md](moonraker-auth.md) |
| Vanilla Fluidd compared with the RatOS fork | Research done, from code only. Vanilla is enough for printing with two toolheads | [fluidd-fork.md](fluidd-fork.md) |

## RatOS bug fixes

Each branch has one commit on top of `v2.1.x-development` (9a820c03) of Rat-OS/RatOS-configurator and no port changes. The branches exist only in the local clone, in the worktrees `upstream/bugs/1` to `5`. The tests in `tests/ratos_bugs` need those worktrees and the stacks `build/bug1` to `5`, so `tests/run_all.sh` does not run them.

The branches of bugs 2 to 5 stay local and unused.

| # | Branch | Commit | Pull request text |
|---|---|---|---|
| 1 | `fix/ratos-status-before-connect` | 22804712 | [text](upstream-prs/1-ratos-status-before-connect.md) |
| 2 | `fix/vaoc-led-setup-helper` | 100dcb2f | [text](upstream-prs/2-vaoc-led-setup-helper.md) |
| 3 | `fix/hybrid-corexy-config-error` | 5b94ea34 | [text](upstream-prs/3-hybrid-corexy-config-error.md) |
| 4 | `fix/vaoc-move-limit` | 6c13f4be | [text](upstream-prs/4-vaoc-move-limit.md) |
| 5 | `fix/vaoc-z-offset-toolhead-message` | 7b79e196 | [text](upstream-prs/5-vaoc-z-offset-toolhead-message.md) |

Bug 1 is already reported upstream as [issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152), open, with the same traceback. Its author offered to close it because the crash stopped appearing. No upstream reports were found for the other bugs.

How these become issues and pull requests: [WORKFLOW.md](WORKFLOW.md). The texts above were written before it and still lack the section on the use of AI.

## Next steps

1. Add the fix for bug 1 to the ported configurator, rebuild it and push the fork.
2. Bug 1 upstream: fill in a comment for issue 152, then the pull request. The owner submits both.
3. Moonraker login, on two branches from upstream without port changes: the first with steps 1 and 2 of the research, the second on top of it with step 3, the login for the configurator's own API. The fork gets both at once; RatOS is offered them one after the other. The work changes the web app, so the fork will carry its own build of it instead of RatOS's.
4. Update UPGRADE.md, ROLLBACK.md, TESTPLAN.md and RISKS.md for the login. The backup in UPGRADE.md already includes Moonraker's database, which holds the configurator's settings.
5. The owner upgrades the printer and runs the test plan.

Step 3 closes a hole that others have too, and the RatOS repository has neither a security policy nor private vulnerability reports. A maintainer is told privately before a public issue describes it.

## Decisions for the owner

1. Vanilla Fluidd: whether to switch. Bug 1 has to be fixed on the printer first.
