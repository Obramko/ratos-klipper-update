# 🐀 RatOS on a current Klipper

**English** · [Українська](README.uk.md)

![Klipper v0.14.0](https://img.shields.io/badge/Klipper-v0.14.0-blue)
![RatOS 2.1.3](https://img.shields.io/badge/RatOS-2.1.3-orange)
![Tests on one printer in progress](https://img.shields.io/badge/tests-one_printer%2C_in_progress-orange)

RatOS 2.1.x is tied to a Klipper from December 2024. This project moves it to **Klipper v0.14.0** and keeps what makes RatOS worth using: the configurator, the macros, IDEX tool changes, copy and mirror mode, and VAOC.

> [!WARNING]
> **One printer runs this, since 29 December 2026.** On my V-Core 4 500 IDEX homing, carriage limits, copy and mirror moves, the bed mesh, a small print with each toolhead and a two-colour print with 79 tool changes went through. A copy print ran well until I cancelled it, a mirror print has not been tried, and two print starts stopped with an error whose cause is not known ([results](docs/STATUS.md)). A mistake in IDEX homing can drive two toolheads into each other, so read [what is not verified](RISKS.md) first and follow the [test plan](TESTPLAN.md) step by step.

## 🎯 Why

I have a RatRig V-Core 4 500 IDEX, and I like RatOS. I don't like being two years behind Klipper.

The last straw was a plugin, [klipper-phase-correction](https://github.com/tetsu97/klipper-phase-correction), that needs a newer Klipper and refused to start on mine. The plugin is not the goal, though. It is only what finally made me do this. The goal is RatOS on a Klipper that is up to date, and that can be updated again next time.

## 📦 What you get

| | Stock RatOS 2.1.3 | This project |
|---|---|---|
| Klipper | v0.12.0-402 | v0.14.0 |
| RatOS macros and your `printer.cfg` | ✅ | ✅ unchanged |
| IDEX: tool changes, copy, mirror | ✅ | ✅ same motion in the offline comparison; a two-colour print is finished, no mirror print yet |
| VAOC and Realtime Analysis with a Moonraker login | ❌ | ✅ uses your login from Fluidd |
| Fluidd | RatOS fork from September 2024 | ✅ the RatOS features on Fluidd 1.39.0 |
| Choose the web interface with `ratos frontend` | Mainsail or RatOS's Fluidd | ✅ our Fluidd, vanilla, RatOS's or Mainsail |
| Spoolman with two toolheads | One active spool for both | ✅ a spool for each toolhead, also in copy and mirror mode; on a printer only the switching is tested so far |
| Phase correction plugin | ❌ does not start | ✅ works on my printer: about 80 % less motor vibration on the left toolhead. The right one gains little and Y nothing, probably because of play in the mechanics |

**For which printers?** I made it for my V-Core 4 500 IDEX. All V-Core 4 and 4.1 models (standard, Hybrid, IDEX; 300, 400, 500 mm) pass the same offline comparison, but nobody has tried them.

## 📚 Documents

| | |
|---|---|
| 🚀 [UPGRADE.md](UPGRADE.md) | Move the printer from stock RatOS, step by step |
| 🧪 [TESTPLAN.md](TESTPLAN.md) | What to test afterwards, and in which order |
| 🧭 [USAGE.md](USAGE.md) | How to use the new features |
| ⏪ [ROLLBACK.md](ROLLBACK.md) | Go back to stock RatOS |
| ⚠️ [RISKS.md](RISKS.md) | What is not verified |
| 📋 [docs/STATUS.md](docs/STATUS.md) | What is going on right now, and the test results |

## 🚀 Moving from stock RatOS

Plan one evening without a print waiting. Your configuration stays as it is.

1. 💾 **Back up**: an SD card image, if you can, plus your config and Moonraker's database.
2. 🔀 **Switch** the configurator to this fork. RatOS's own update script then brings the new Klipper.
3. ⚡ **Flash every board.** The new Klipper does not talk to the old firmware.
4. 🖥️ **Install our Fluidd**, if you want it: `ratos frontend fluidd`.
5. 🧪 **Test**, from "does it start" to the first print, in exactly that order.

👉 Every command is in **[UPGRADE.md](UPGRADE.md)**, every test in **[TESTPLAN.md](TESTPLAN.md)**.

### 📥 Ready-made forks

You don't have to build anything. The forks are public, and the printer installs and updates from them:

| Fork | Branch | State |
|---|---|---|
| [Obramko/klipper](https://github.com/Obramko/klipper/tree/ratos-mainline/v2.1.x) | `ratos-mainline/v2.1.x` | 📦 published, runs on one printer, tests in progress |
| [Obramko/RatOS-configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment) | `v2.1.x-mainline-deployment` | 📦 published, runs on one printer, tests in progress |
| [Obramko/fluidd](https://github.com/Obramko/fluidd) | `ratos/v1.39.0` | 📦 published, runs on one printer, tests in progress |

The scripts in this repository build all of them, so you can check that a fork contains exactly what is described here.

## ⏪ Going back

You can return to stock RatOS from any step: switch the configurator back, let RatOS restore its Klipper, flash the boards again.

👉 **[ROLLBACK.md](ROLLBACK.md)** starts with a table: where you stopped and what to do from there.

## 🔍 What is different from upstream

Every change is listed here. When one is merged upstream, its state changes and it disappears from this fork with the next update.

- 🟢 **merged**: accepted upstream
- 🟡 **offered**: an issue or pull request is open upstream
- ⚪ **not offered yet**: only in this project so far
- 🔧 **part of the port**: only makes sense together with the new Klipper, so it is not offered

### Klipper

| Change | State | Link |
|---|---|---|
| Six RatOS commits: bed mesh without stalls, warnings about slow macros | 🔧 part of the port; re-applied, by Tom Glastonbury | [patches](klipper/PROVENANCE.md) |
| Refuse to home Z when Beacon reports metal too close | ⚪ not offered yet | [why](klipper/PROVENANCE.md) |

### RatOS configurator

| Change | State | Link |
|---|---|---|
| Kinematics, IDEX state, homing, named offsets | 🔧 part of the port | patches 0001–0004 |
| Beacon true zero and mesh | 🔧 part of the port | patches 0005–0006 |
| Resonance tests and belt graphs | 🔧 part of the port | patches 0007, 0009 |
| Updates follow these forks | 🔧 part of the port | patch 0008 |
| 🐛 Klipper crashes at startup with Fluidd open | 🟡 offered: issue open | [issue 152](https://github.com/Rat-OS/RatOS-configurator/issues/152#issuecomment-8189392565) |
| 🔑 Moonraker login for VAOC, Realtime Analysis and the configurator's server | ⚪ not offered yet; being prepared | [text](docs/upstream-prs/login-1.md) |
| 🔑 The configurator's own API asks for that login too, if Moonraker does | ⚪ not offered yet; an improvement for printers with logins | [text](docs/upstream-prs/login-2.md) |
| ⚡ Board version check with the new Klipper | 🔧 part of the port | patch 0011 |
| ⚡ Firmware for toolboards with an STM32F042 still fits | 🔧 part of the port | patch 0012 |
| 🐛 A failed flash is reported as successful | 🟡 offered: issue open | [issue 161](https://github.com/Rat-OS/RatOS-configurator/issues/161) |
| 🐛 Klipper stays stopped when the board is not found | ⚪ not offered yet; being prepared | [text](docs/upstream-prs/flash-2-klipper-stopped.md) |
| 🐛 Loading and unloading filament run in copy and mirror mode | ⚪ not offered yet; being prepared | [text](docs/upstream-prs/filament-copy-mode.md) |
| 🐛 The configurator does not start after an update on a 64-bit system, because of pnpm 12 | ⚪ only for these forks | [details](docs/web-build.md#the-pnpm-problem) |
| 📈 Realtime Analysis uses the shaper formulas of the new Klipper | 🔧 part of the port | [details](docs/web-build.md#the-shaper-fix) |
| 🐛 The VAOC camera keeps sending video after the page is closed, and loads the Pi | ⚪ not offered yet; in the source, not in the published build yet | [details](docs/web-build.md#the-vaoc-video) |
| 🖥️ `ratos frontend` offers three versions of Fluidd | ⚪ only for these forks | [details](docs/cli-fluidd.md) |
| 🪝 A user hook for tool changes, `_USER_AFTER_TOOLCHANGE` | ⚪ not offered yet; waits for RatOS's move to Kalico | [details](docs/spoolman.md#offering-it-upstream) |
| 🧵 Spoolman counts both spools in copy and mirror mode | ⚪ only for these forks | [details](docs/spoolman.md) |

### Fluidd

| Change | State | Link |
|---|---|---|
| 🎛️ RatOS's features on a current Fluidd: mode buttons, load dialog, extruder card, filament check, logo, theme | ⚪ only for these forks | [list](docs/fluidd-port.md) |
| 🧵 The spool of each toolhead can be checked and changed before a print, IDEX only | ⚪ only for these forks | [details](docs/spoolman.md#the-dialog-before-a-print) |
| 🐛 Bugs of the RatOS fork in these features | fixed here; the fork looks abandoned | [list](docs/fluidd-port.md#bugs-of-the-ratos-fork) |
| 🐛 Vanilla: the questions about loading and clearing a bed mesh are swapped | ⚪ not offered yet | [details](docs/fluidd-port.md#where-to-report) |
| 🐛 Vanilla: settings can be overwritten after a failed read | ⚪ not offered yet | [details](docs/fluidd-port.md#where-to-report) |

### Phase correction plugin

| Change | State | Link |
|---|---|---|
| Calibration skips carriage modes that RatOS refuses | ⚪ not offered yet | [issue text and patch](phase-correction) |

## 🧪 How it was checked

- The same G-code runs on the old and on the new stack, and the position of **every stepper** is compared after each command.
- Rat Rig's whole commissioning guide is played through, from the first jog to the first print.
- Firmware is compiled with the compiler that RatOS uses: 48 of RatOS's 49 boards build, and the last one does not build with the old Klipper either. The configurator's own code flashed simulated boards with it.
- The web app was built from source, compared with RatOS's own build, and started in a container like the printer.
- What needs a real motor, endstop or probe is being tested on my printer now. The full list is in [RISKS.md](RISKS.md), the results so far in [docs/STATUS.md](docs/STATUS.md).

## 🤖 About AI

Most of the code, tests and documents here were written with Claude Code. I make the decisions, read what goes upstream and submit it myself. Issues and pull requests say the same.

## 🛠️ Build it yourself

This repository holds patches and scripts, not forked trees. You need `git`, `docker` and [`uv`](https://docs.astral.sh/uv/).

```bash
./rebuild.sh
```

```bash
tests/run_all.sh
```

| | |
|---|---|
| [fork.conf](fork.conf) | Pinned versions |
| [docs/WORKFLOW.md](docs/WORKFLOW.md) | How changes are made and offered upstream |
| [PLAN.md](PLAN.md) | The full audit and the decisions |

## 🔮 Later

- Switching between Klipper and Kalico, perhaps right from the `ratos` command.

## ⚖️ License

The scripts, tests and documents of this project are under the [GNU GPL v3](LICENSE), like Klipper. The patches and the test configs contain parts of Klipper, RatOS and Fluidd, which stay under the terms of their authors. RatOS-configurator [has no license yet](https://github.com/Rat-OS/RatOS-configurator/issues/157), so this license does not cover its code.

## 🙏 Thanks

To the [RatOS](https://github.com/Rat-OS) team, [Klipper](https://github.com/Klipper3d/klipper), [Fluidd](https://github.com/fluidd-core/fluidd), and [RatOS-kalico](https://github.com/Maximilian-Ha/RatOS-kalico), whose approach this repository borrows.

This is an unofficial project. Please don't report its problems to RatOS or Klipper.
