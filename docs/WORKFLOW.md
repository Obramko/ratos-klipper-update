# Workflow for changes and upstream contributions

Agreed with the owner on 2026-12-28. Since 2026-12-29: issues only. Pull requests wait until RatOS has a contribution policy or asks for one.

## Rules

1. Every commit is authored with the owner's personal address, not the work one.
2. Only the changes that are needed. Existing code stays as it is wherever possible.
3. A RatOS bug that reproduces on unmodified upstream and can be fixed also gets its own branch, made from upstream without any port changes, so that it can become a pull request.
4. The agent never submits an issue, a comment or a pull request. It fills in the form in the owner's Chrome and shows it. The owner reads it and submits it.
5. The issue comes first, then the pull request that links to it.
6. Every issue and pull request says openly that AI was used, for what, and how the bug and the fix were checked. What was not tested on a printer is named as such.
7. The agent may push `fix/...` branches to `Obramko/RatOS-configurator` without asking each time (owner, 2026-12-28). The fork is public, so a branch is pushed only when its pull request form is about to be filled in.
8. Every change compared with upstream is documented, and the README links its issue and pull request with their state. When one is merged, the state is updated.
9. The README, UPGRADE, ROLLBACK, TESTPLAN, USAGE and RISKS exist in English and Ukrainian. A change goes into both languages in the same commit; `tests/test_translations.py` compares their commands and structure.
10. A hole that endangers other users is reported to a maintainer privately first. The configurator's API without a login is not one: RatOS is made for a trusted local network, so our change is an improvement (owner, 2026-12-28).
11. Nothing is posted upstream before our fork runs on the owner's printer (owner, 2026-12-28). Until then the texts wait in `docs/upstream-prs`. Before posting, what was seen on the printer goes into them.
12. Every issue, comment and pull request links the fork and explains that the work was done for it and is useful upstream too, see [below](#where-the-change-comes-from).
13. A change to documentation only is committed and pushed without running the tests (owner, 2026-12-29). Patches, scripts and tests still need them.

## What RatOS asks for

Checked on 2026-12-28.

| Topic | Finding | Source |
|---|---|---|
| Policy on AI | None found in the repositories | Search of the Rat-OS organisation |
| Attitude to AI in practice | A maintainer closed an AI-written report: it did not follow the bug template and read as a theoretical analysis of the code. They asked for a report submitted by a human. The follow-up with measurements from a real printer, which also names the AI, is still open | [Issue 155](https://github.com/Rat-OS/RatOS-configurator/issues/155), [issue 156](https://github.com/Rat-OS/RatOS-configurator/issues/156) |
| Licence | The configurator repository has no licence file. The Klipper modules in `configuration/klippy` say GPLv3; the web app, macros and printer templates say nothing. A request to add a licence is open and unanswered | [Issue 157](https://github.com/Rat-OS/RatOS-configurator/issues/157) |
| Issue before pull request | Not written down for the configurator, and many merged pull requests link no issue. The guide in Rat-OS/RatOS asks for an issue or a sufficient description, but it is a copy of the MainsailOS guide | [CONTRIBUTING.md](https://github.com/Rat-OS/RatOS/blob/v2.1.x/CONTRIBUTING.md) |
| Issue form | Blank issues are disabled. The bug form requires what happened, what was expected and how to reproduce it | [bug_report.yml](https://github.com/Rat-OS/RatOS-configurator/blob/v2.1.x-development/.github/ISSUE_TEMPLATE/bug_report.yml) |
| Target branch | The README says "the v2.x branch" for bug fixes. In practice fixes are merged into `v2.1.x-development`, and CodeRabbit reviews pull requests to it | [README](https://github.com/Rat-OS/RatOS-configurator#contributing) |
| Titles | `fix(scope): description` | Merged pull requests |
| Size | One topic per pull request. A maintainer removed an unrelated change from one before merging it | [PR 134](https://github.com/Rat-OS/RatOS-configurator/pull/134) |

So a report needs something seen on a real printer. Bugs known only from reading the code are likely to be turned down.

## Steps for one bug

Steps 1 to 3 can be done at any time, steps 4 and 5 only after rule 11 is met.

1. Search upstream for an existing issue. If there is one, add to it instead of opening another.
2. Reproduce the bug on unmodified RatOS: offline by the agent, and on the printer by the owner where it is safe.
3. Fix it on a `fix/...` branch from `v2.1.x-development`, with a test in `tests/ratos_bugs`.
4. Fill in the bug form in Chrome and stop. The owner submits it.
5. Push the branch to the owner's fork, open the pull request form against `v2.1.x-development`, fill it in with the issue number and stop. The owner submits it.
6. Record the links in [STATUS.md](STATUS.md).

## Where the change comes from

A section in each issue and pull request, before the one on AI:

> **Background:** I maintain [a fork of the configurator](https://github.com/Obramko/ratos-klipper-update) that runs RatOS 2.1.x on Klipper v0.14.0. This change was made for it, but it does not depend on the new Klipper and fixes the same problem in RatOS as it is. The branch is based on `v2.1.x-development` and contains nothing else from the fork.

A comment needs only a sentence:

> I found and fixed this while working on [my fork of the configurator](https://github.com/Obramko/ratos-klipper-update), which runs RatOS 2.1.x on Klipper v0.14.0. The bug does not depend on that, RatOS as it is has it too.

Leave out what is not true for the change at hand.

## AI disclosure

A section at the end of each issue and pull request, adjusted to what was really done:

> **Use of AI:** I used Claude Code to trace the cause, write the fix and draft this text. The bug was reproduced and the fix checked by running Klipper offline in batch mode with my V-Core 4 IDEX config. On my printer: [what was seen there, or "not tested"].
