# `Communication timeout during homing`

Investigated on 2026-12-30 from the printer's Klipper logs, both Klipper trees and the state of the running Raspberry Pi. Nothing was changed on the printer and nothing below is a tested fix.

## Answer

- **Is it our port?** Nothing found points to it. The limit is the same 25 ms in both versions, our patches do not touch this path, and for the first 75 minutes after the switch the new Klipper had the same low latency as the old one.
- **What did change:** at 10:40 on 29 December the VAOC page was opened, and the VAOC camera has streamed 1080p ever since. From that minute on every board answers more slowly. All five timeouts came after it.
- **Proven:** the camera has been streaming since 10:40:13, and latency rose at that moment. **Not proven:** that this latency causes the timeouts. The numbers fit (p = 0.08), and others have reported the same, but the test with the camera off is still to be done: [see below](#the-test-that-decides-it).
- **"It did not happen before"** can't be checked from the logs. The old logs contain about 6 seconds of X homing. At the new failure rate they would show no error 9 times out of 10.

## The events

All five are on Klipper `v0.14.0-7-g74a002d5c`, on a Raspberry Pi 4.

| Time | Message | Homing time before it | Load | Pi |
|---|---|---|---|---|
| 29 Dec, 10:57 | `Error during homing contact: Communication timeout during homing` | fourth nozzle contact | 1.9 | 41 °C |
| 29 Dec, 12:22 | the same | first contacts after heating | 1.1 | 41 °C |
| 30 Dec, 14:56 | `Error during homing dual_carriage: Communication timeout during homing` | about 3.5 s | 2.1 | 44 °C |
| 30 Dec, 15:18 | the same | about 0.4 s | 3.3 | 60 °C |
| 30 Dec, 17:52 | `Error during homing stepper_x: Communication timeout during homing` | about 2 s | 1.7 | 43 °C |

So the X error exists, on both carriages. It comes at different moments of the move, not at the endstop only.

In all five cases, for every board: no `bytes_retransmit`, no `bytes_invalid`, `srtt` of 2 ms or less, `rto` at its minimum. No data was lost; an answer was late. The Pi was not throttled (`throttled=0x0`).

None of the logs contains `No trigger on`, `Lost communication` or a `Timer too close` shutdown. The only `Timer too close` in them is part of a warning text of the phase correction plugin.

## How much each side covers

Homing is not logged. It was measured from the `Stats` lines: while a board is watched, about 1,590 bytes/s go to it.

| | Old Klipper, 23–28 Dec | New Klipper, 29–30 Dec |
|---|---|---|
| Log time with `Stats` | 4.1 h | 6.3 h |
| X and dual carriage | 3 moves, 6 s | 34 moves, 150 s |
| Beacon at 25 ms | 42 episodes, 72 s | 104 episodes, 198 s |
| Beacon at 50 ms | none | 90 episodes, 121 s |
| Timeouts | 0 | 5: three on X, two on Beacon at 25 ms |

If both versions failed equally often, all five errors would still land on the new side in 37 % of cases. This does not show a difference between the versions, and does not rule one out.

The first X errors came after the phase correction plugin was installed (30 Dec, 12:36). The plugin mutes itself while homing and reads the drivers only after the move. X was homed for 67 s without it and 82 s with it, too little to accuse it or clear it.

## Which limit applies

| Homing | Endstop on | Motors on | Limit |
|---|---|---|---|
| X | toolboard T0 | Octopus | 25 ms, `TRSYNC_TIMEOUT` |
| Dual carriage | toolboard T1 | Octopus | 25 ms, `TRSYNC_TIMEOUT` |
| Y | Octopus | Octopus | 250 ms, `TRSYNC_SINGLE_MCU_TIMEOUT` |
| Z and nozzle contact | Beacon | Octopus | `[beacon] trsync_timeout`, now 50 ms |

`trsync_timeout: 0.05` in `[beacon]` does **not** cover X. `TRSYNC_TIMEOUT` is a constant in `klippy/mcu.py`, and Klipper has no setting for it.

Each board reports every 7.5 ms, the Raspberry Pi passes that on, and each report buys the other board 25 ms. One delay of about 17 ms is therefore enough to stop the homing.

## Old and new code

| Part | Difference |
|---|---|
| `TRSYNC_TIMEOUT`, `TRSYNC_SINGLE_MCU_TIMEOUT` | none |
| Firmware `trsync.c`, `endstop.c` | none |
| `trdispatch.c` | v0.14.0 fixes a comparison that could send a board an earlier deadline. The old Klipper has that bug, so the new one should be safer here |
| `mcu.py` | the first deadline is sent earlier, which also helps |
| `serialqueue.c`, `clocksync.py` | reworked, with shorter locks. No defect found by reading |
| `homing.py`, X and Y | rearranged, same sequence. Z now goes through a probe session |
| Steps while homing | same 50 ms pieces, 100 ms ahead; computed in separate threads now |
| `ratos_homing.py` (ours) | two calls for the Z hop only |
| `ratos_hybrid_corexy.py` (ours) | which motors belong to which endstop is unchanged |

Reading code can't exclude a timing effect of the new threads on a busy Raspberry Pi.

## The camera

| Evidence | Value |
|---|---|
| Raspberry Pi started | 26 Dec, 18:47 |
| VAOC page opened (web server log) | 29 Dec, 10:40 |
| Streaming threads of the camera process created | 29 Dec, 10:40:13, none before |
| Frames delivered by 30 Dec, 18:20 | 3,367,226, that is 31 hours at 30 per second: without a break since then |
| USB mode of the camera now | its highest bandwidth setting (3 × 1020 bytes) |
| CPU of its process, printer idle | about 16 % of one core, plus kernel work |

All four boards and the camera share one USB 2.0 bus.

Share of `Stats` lines with an average round trip of 1 ms or more, printer at rest:

| | Octopus | T0 | T1 | Beacon |
|---|---|---|---|---|
| Old Klipper, 28 Dec | 0 % | 0 % | 0.1 % | 0.9 % |
| **New** Klipper, 29 Dec before 10:40 | 0 % | 0 % | 0 % | 6 % |
| New Klipper, 29 Dec after 10:45 | 31 % | 11 % | 9 % | 70 % |
| New Klipper, 30 Dec | 48–88 % | 26–63 % | 23–67 % | 80–100 % |

Homing at the 25 ms limit, both versions together: 166 s with the camera idle and no error, 260 s with it streaming and five errors. By chance alone that happens in 8 % of cases.

Not known:

- **USB or CPU.** The camera loads both. `Stats` shows averages, not the one late answer.
- **Why it keeps streaming.** The camera process streams as long as it believes that a viewer is connected. RatOS's page doesn't close its connection when one leaves the page (`useWebRTC` has no cleanup). The camera-streamer on the printer (`f1627aa`, December 2023) can't notice lost viewers either; the keep-alive check for that came in later versions. A packet capture on the owner's computer (headers only, 30 December, 20:35) confirms it: the Pi sends two separate video streams there, about 2 Mbit/s each, to two UDP ports on which no program listens. No VAOC tab is open. The computer answers with "destination unreachable" about once a second, and camera-streamer carries on. The page was opened twice (29 December 10:40, 30 December 17:53), so probably every visit leaves one more stream behind until crowsnest is restarted. The same is reported in [camera-streamer 123](https://github.com/ayufan/camera-streamer/issues/123). Our port changes neither side.
- **The old errors.** An earlier VAOC session, with the camera on until the next reboot, would explain the owner's rare timeouts on the old Klipper. There are no logs from then.

The camera does not explain why Klipper sometimes reaches a board only on its second try: on 29 December that happened before 10:40 too.

## Known reports

- [Configurable timeout](https://klipper.discourse.group/t/configurable-timeout/12032), Klipper forum: 25 minutes of homing without an error with the webcam off, a timeout after turning it on again. That was on a test branch of Klipper.
- In the same thread Klipper's author explains the error by a delay of at least 15 ms in the USB system, and objects to a setting that hides a real problem.
- [Klipper 4861](https://github.com/Klipper3d/klipper/issues/4861): the same error without retransmits; other USB devices and HDMI settings made the difference.
- [Kalico 88](https://github.com/KalicoCrew/kalico/issues/88): request to make the limit configurable, closed as completed.
- No report was found that v0.13 or v0.14 made this error more frequent.

## The test that decides it

About 15 minutes, on the owner's printer, with the present Klipper.

1. Close every tab with the VAOC page.
2. In Fluidd, restart the service `crowsnest`. Don't open VAOC again.
3. Home all axes, then send `G28 X` 20 times. Stop at the first error.
4. Open the VAOC page, wait for the picture, and send `G28 X` 20 times again.

| Result | Meaning |
|---|---|
| Off: no error. On: errors | The camera is the cause. The port is not |
| Off: errors too | Not the camera alone. Next: the same test without phase correction, then on the old Klipper |
| No error in either | Too rare that day. Repeat |

At the present rate, about one error in 35 s of homing X, 20 rounds with the camera off should bring around five errors if the camera does not matter; none at all would have a chance of about 1 %. The rate comes from three events, so it is rough. `Stats` shows at once whether step 2 worked: `srtt` of the board `mcu` goes back to 0.000.

## Options

| Option | Cost | Risk |
|---|---|---|
| **1. Restart `crowsnest` after using VAOC** (recommended, starting with the test) | A click each time | None for the printer; both cameras are gone for a few seconds |
| 2. Close the stream when one leaves the VAOC page | [Patch written](web-build.md#the-vaoc-video) on 30 December, needs a new build of the configurator; a RatOS bug report | Low. A browser that quits, or a computer that goes to sleep, can still leave a stream behind |
| 3. `TRSYNC_TIMEOUT = 0.05` in our Klipper fork | One line, one more patch to maintain | Hides the cause. Longer travel, see below. Applies to every homing across two boards |
| 4. X endstops wired to the Octopus | New wires through both cable chains, config change | Limit becomes 250 ms for X. Does nothing for Beacon |

Option 3 makes sense only if the test clears the camera, or as a stopgap.

### What a longer limit costs

The limit only matters if a board goes silent just when the endstop triggers. In a normal homing the carriage stops as before. Longest travel after the trigger:

| Limit | First approach, 50 mm/s | Second approach, 25 mm/s |
|---|---|---|
| 25 ms (now) | 1.25 mm | 0.6 mm |
| 50 ms | 2.5 mm | 1.25 mm |
| 100 ms | 5 mm | 2.5 mm |

25 mm/s is Klipper's default, half of `homing_speed`; the config sets nothing else. How far the carriages can go behind the switches before they hit something was not measured. Measure it before choosing option 3.
