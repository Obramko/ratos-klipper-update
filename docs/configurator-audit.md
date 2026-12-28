# The configurator and Klipper v0.14.0

Everything in the RatOS configurator that depends on Klipper, checked against the new version, and whether it can still compile and flash the boards. Done on 2026-12-28, offline.

Compared: RatOS's Klipper `2817b348` (v0.12.0-402, "old") and our fork `74a002d5` (v0.14.0-7, "new"). Configurator `9a820c03` with patches 0001 to 0012, Moonraker `71f9e67`.

## Result

**Can the configurator flash these boards with the new Klipper? Yes, as far as it can be shown without the boards.** Its own server code and scripts compiled and flashed a simulated Octopus v1.1, two EBB42 v1.2 and the Raspberry Pi, and read the new version back from each. It needs patch 0011 for the version shown on the hardware page.

| | |
|---|---|
| **Proven by running** | Compiling 48 of the 49 boards; `mellow-fly-sht-36-v3` fails with the old Klipper too. `ratos flash`, "Flash again", DFU mode, and the recovery of a board that got stuck in DFU mode, with the owner's four devices. The images are linked for the right address and carry the right serial number. The version check with old and new firmware |
| **Read in the code** | The step into the bootloader is done by the firmware that is on the board now, so the first flashing starts exactly as before. USB names and ids are the same in the new firmware, so `/dev/RatOS/…` keeps its names |
| **Only on the hardware** | Whether the board really restarts into its bootloader, whether `dfu-util` reaches it, and whether the new firmware starts and connects over the real USB |

**Success messages.** RatOS reports success when the device is there five seconds after flashing, even if nothing was written to it. Patch 0013 changes that: success now needs a sign that the firmware was written. The first flashing after the switch already uses it. Compare the version of every board all the same.

What broke, and what was done:

| Problem | Who has it | State |
|---|---|---|
| The hardware page calls every board unresponsive | Everybody | Fixed, patch 0011 |
| The firmware does not fit the AY Caramba and the LDO Orbitool O2 | Owners of these toolboards | Fixed, patch 0012 |
| Klipper does not start on an IDEX printer that has shaper values in `[input_shaper]` | IDEX owners who added them. RatOS does not, and this printer has none | Not a bug to patch: a step for the upgrade guide, see [below](#idex-with-values-in-input_shaper) |
| Realtime Analysis calculates `ei`, `2hump_ei` and `3hump_ei` with the old formulas | Everybody, numbers only | Open: needs a build of the web app, see [below](#realtime-analysis) |

Nothing else was found that worked with the old Klipper and fails with the new one. Of 778 generated configurations, none loads in the old version and fails in the new one, and the macros of 81 of them behave the same.

## Fixes

### 0011: board version check

`src/scripts/check-version.py` passed the serial connection to `mcu.CommandQueryWrapper`, which now takes a connection helper. The page got an error for every board. The script now uses `SerialReader.send_with_response()`, which both versions have.

Test: `tests/test_check_version.py`. It runs the script against Klipper's Linux firmware in all eight combinations of old and new Klipper, old and new firmware, idle and configured board. RatOS's own script fails in every combination with the new Klipper (`CHECK_VERSION_STOCK=1`), and only there.

### 0012: two toolboards with 32 KB of flash

Klipper replaced `WANT_DISPLAYS`, `WANT_SENSORS` and `WANT_GPIO_BITBANGING` with one option per device, all on by default. RatOS's `firmware.config` files switch the old names off, which no longer does anything. The firmware got 6858 bytes too big for the AY Caramba and 5553 bytes for the Orbitool O2. The patch switches off the devices that were not in their firmware before. The files still work with the old Klipper.

On all other boards the firmware grows by about 7.5 KB and fits.

### How patches to `src/scripts` get into the fork

The printer gets the deployment branch, where RatOS's build has moved `src/` to `app/` and compiled the web app. Scripts are copied unchanged, so `scripts/build-configurator-fork.sh` now applies `src/scripts/` patches to `app/scripts/`. It stops if a patch touches the compiled part. A build of the web app from source uses the patches as they are.

## Compiling and flashing

### The path

| Step | Uses from Klipper | Holds? | How known |
|---|---|---|---|
| `compileFirmware()` in `src/server/routers/mcu.ts`, `klipper-compile.sh` | `.config`, `make olddefconfig`, `make clean`, `make`, `out/klipper.bin` | Yes, with 0012 | Run, 48 of 49 boards; the last one fails with both versions |
| `CONFIG_USB_SERIAL_NUMBER` in `firmware.config` | The option's name | Yes. The serial number is in the image | Run |
| `flash-path.sh` with `/dev/RatOS/<board>` | `make flash FLASH_DEVICE=`, `scripts/flash_usb.py` | Yes. The only change in `flash_usb.py` is the new place of the CAN flash tool | Run with a simulated board |
| `dfu-flash.sh`, `flash-path.sh`'s recovery | `make flash FLASH_DEVICE=0483:df11` | Yes | Run with a simulated board |
| `boards/rpi/flash.sh` | `make flash`, `scripts/flash-linux.sh` | Yes. `/usr/local/bin/klipper_mcu` is replaced | Run |
| Boards with Katapult | `lib/katapult/flashtool.py`, was `lib/canboot/flash_can.py` | Options `-d` and `-f` are the same. Starts with Python 3.9 | `--help` run, rest read |
| `lib/hidflash`, `lib/rp2040_flash`, `flash-linux.sh` | | Unchanged | Compared |
| `src/scripts/ratos.rules`, the boards' `.rules` | USB vendor "Klipper", ids `1d50:614e`, serial number | Unchanged | Compared |
| `boardVersion`, `klipperVersion` | `git describe` and the version in the firmware | Both give `v0.14.0-7-g74a002d5c`. Needs the tag `v0.14.0` in `~/klipper`; without it the page shows no version | Run |
| `klipper-post-merge.sh`, `klipper-mcu-update.sh` | Git's `post-merge` hook | Works as before: only after a `git pull`, not after the switch to the fork | Read |

### The flashing test

`tests/flash/run.sh` calls the configurator's own server code in a Debian 11 container: `boardVersion`, `flashAllConnected` (this is `ratos flash`), `flashViaPath`, `dfuFlash`. The scripts, `sudo`, `make flash` and `flash_usb.py` are the real ones. `lsusb`, `dfu-util`, `service` and `systemctl` are replaced by `tests/flash/hardware.py`. Each board is Klipper's Linux firmware behind a pseudo terminal.

The stand-in for `dfu-util` checks what a real board would need: the start address, and the serial number in the image. After "flashing", the board comes back with the firmware version and the name found in the image.

| Scenario | Old Klipper | New Klipper |
|---|---|---|
| Version of three boards with the old firmware | passes | passes. Fails with RatOS's own script |
| `ratos flash`: Octopus, two EBB42, Raspberry Pi, then versions read back | passes | passes |
| "Flash again" on the hardware page | passes | passes |
| Board in DFU mode | passes | passes |
| Flashing breaks off, the board stays in DFU mode, RatOS flashes it again | passes | passes |
| Nothing was written, the board still runs the old firmware | **reported as success** | reported as failed, with patch 0013 |
| The firmware of the Raspberry Pi does not compile | not run | reported as failed, with patch 0013 |
| Written, but `dfu-util` ends with an error while the board leaves DFU mode | not run | passes |
| The board is not there, or Klipper's folder is not | not run | reported as failed, and Klipper runs, with patch 0014 |

| Board | `dfu-util` address | Image old | Image new | Flash |
|---|---|---|---|---|
| Octopus v1.1 (STM32F446) | 0x8008000 | 31864 | 39608 | 512 KB |
| EBB42 v1.2 (STM32G0B1) | 0x8000000 | 30932 | 38480 | 128 KB |

**The Raspberry Pi.** On this printer it still runs firmware from the RatOS image of July 2024. The cause was not found: in the test `ratos flash` does update it, with both versions. The hardware page and the setup wizard leave the Raspberry Pi out, so flashing the boards there never updates it. That would explain it, but it is a guess. `boards/rpi/flash.sh` also hid its errors until patch 0013. Check the version in Mainsail.

### When a flash counts as written (patch 0013)

The device must be back, and one of these must be true:

- `make flash` ended without an error, or
- `dfu-util` printed `File downloaded successfully`. It does so after the board has accepted the last block and before it leaves DFU mode. Errors that come later do not matter then.

| Device | Tool | Ends with an error although written | Ends without an error although not written |
|---|---|---|---|
| Octopus v1.1, EBB42 v1.2 | `dfu-util` 0.9 through `flash_usb.py` | Yes, while leaving DFU mode. Covered by the line above | No: every error before that line ends the program with an error |
| Raspberry Pi | `flash-linux.sh` | Only if a restart of its own fails after copying. Reported as failed | No, it stops at the first error |
| Boards with Katapult, RP2040 | `flashtool.py`, `rp2040_flash` | Possible at the restart after writing. Reported as failed | No |

This was read in the source of each tool, `dfu-util` in the version of Debian 11. The real `dfu-util` was not run against a board. `hid-flash` can end without an error although it wrote nothing, if the bootloader is too old. No board of RatOS uses it.

A board that was written but is reported as failed is safe: flash it again, or compare its version.

### What to watch while flashing

1. Leave the SD card slot of the Octopus empty, as RatOS asks.
2. Each board disappears for a few seconds and comes back. With `ls -l /dev/RatOS/` there must be three names afterwards: `btt-octopus-11`, `btt-ebb42-12-t0`, `btt-ebb42-12-t1`.
3. A line about a failed `dfu-util` followed by "Attempting to recover" is RatOS's second try, not yet a failure.
4. If a board does not come back, `lsusb | grep 0483:df11` shows whether it waits in DFU mode. Then flash it with the DFU button on the hardware page, one board at a time.
5. At the end all four versions must be `v0.14.0-7-g…`. The versions are the proof, not the messages.

### All boards

Compiled with `tests/compile_boards.sh`, printed with `tests/boards_table.py`. Sizes in bytes. Chip, start address, crystal, USB ids and serial number are the same in both versions on every board. No board lost a feature that its firmware had. Every firmware has new commands for I2C and software SPI, so old firmware does not work with the new Klipper.

| Board | Chip | Start | Old | New | Size old / new / flash | Differences |
|---|---|---|---|---|---|---|
| ay-caramba | stm32f042x6 | 0x8000000 | ok | ok | 22836 / 22404 / 32768 |  |
| btt-ebb36-10 | stm32f072xb | 0x8000000 | ok | ok | 30236 / 37684 / 131072 |  |
| btt-ebb36-11 | stm32g0b1xx | 0x8000000 | ok | ok | 30936 / 38488 / 131072 |  |
| btt-ebb36-12 | stm32g0b1xx | 0x8000000 | ok | ok | 30936 / 38488 / 131072 |  |
| btt-ebb42-10 | stm32f072xb | 0x8000000 | ok | ok | 30236 / 37684 / 131072 |  |
| btt-ebb42-11 | stm32g0b1xx | 0x8000000 | ok | ok | 30936 / 38488 / 131072 |  |
| btt-ebb42-12 | stm32g0b1xx | 0x8000000 | ok | ok | 30932 / 38480 / 131072 |  |
| btt-ebb42-gen2-10 | stm32g0b1xx | 0x8000000 | ok | ok | 30944 / 38500 / 131072 |  |
| btt-kraken | stm32h723xx | 0x8020000 | ok | ok | 31256 / 38904 / 262144 | clock 400 → 520 MHz |
| btt-manta-e3ez | stm32g0b1xx | 0x8002000 | ok | ok | 31024 / 38556 / 131072 |  |
| btt-manta-m4p | stm32g0b1xx | 0x8002000 | ok | ok | 31024 / 38560 / 131072 |  |
| btt-manta-m4p-22 | stm32g0b1xx | 0x8002000 | ok | ok | 31028 / 38564 / 131072 |  |
| btt-manta-m5p | stm32g0b1xx | 0x8002000 | ok | ok | 31024 / 38556 / 131072 |  |
| btt-manta-m8p | stm32g0b1xx | 0x8002000 | ok | ok | 31024 / 38560 / 131072 |  |
| btt-manta-m8p-11 | stm32g0b1xx | 0x8002000 | ok | ok | 31028 / 38568 / 131072 |  |
| btt-manta-m8p-20 | stm32h723xx | 0x8020000 | ok | ok | 31300 / 38940 / 262144 | clock 400 → 520 MHz |
| btt-octopus-11 | stm32f446xx | 0x8008000 | ok | ok | 31864 / 39608 / 524288 |  |
| btt-octopus-11-407 | stm32f407xx | 0x8008000 | ok | ok | 31836 / 39548 / 524288 |  |
| btt-octopus-max-ez | stm32h723xx | 0x8020000 | ok | ok | 31272 / 38928 / 262144 | clock 400 → 520 MHz |
| btt-octopus-pro-429 | stm32f429xx | 0x8008000 | ok | ok | 31824 / 39632 / 524288 |  |
| btt-octopus-pro-446 | stm32f446xx | 0x8008000 | ok | ok | 31880 / 39632 / 524288 |  |
| btt-octopus-pro-h723 | stm32h723xx | 0x8020000 | ok | ok | 31276 / 38932 / 262144 | clock 400 → 520 MHz |
| btt-octopus-pro-h723-11 | stm32h723xx | 0x8020000 | ok | ok | 31284 / 38940 / 262144 | clock 400 → 520 MHz |
| btt-sb-2209-10-rp2040 | rp2040 | 0x10000100 | ok | ok | 59904 / 74752 / 2097152 |  |
| btt-sb-2209-10-stm32 | stm32g0b1xx | 0x8000000 | ok | ok | 30948 / 38504 / 131072 |  |
| btt-sb-2240-10-stm32 | stm32g0b1xx | 0x8000000 | ok | ok | 30948 / 38504 / 131072 |  |
| btt-skr-14 | lpc1768 | 0x4000 | ok | ok | 29248 / 35956 / 524288 |  |
| btt-skr-14-turbo | lpc1769 | 0x4000 | ok | ok | 29264 / 35972 / 524288 |  |
| btt-skr-2-407 | stm32f407xx | 0x8008000 | ok | ok | 31828 / 39536 / 524288 |  |
| btt-skr-2-429 | stm32f429xx | 0x8008000 | ok | ok | 31832 / 39616 / 524288 |  |
| btt-skr-3 | stm32h743xx | 0x8020000 | ok | ok | 31408 / 38988 / 2097152 |  |
| btt-skr-3-ez | stm32h743xx | 0x8020000 | ok | ok | 31412 / 38996 / 2097152 |  |
| btt-skr-3-ez-h723 | stm32h723xx | 0x8020000 | ok | ok | 31272 / 38924 / 262144 | clock 400 → 520 MHz |
| btt-skr-3-h723 | stm32h723xx | 0x8020000 | ok | ok | 31264 / 38916 / 262144 | clock 400 → 520 MHz |
| btt-skr-mini-e3-30 | stm32g0b1xx | 0x8002000 | ok | ok | 31032 / 38568 / 131072 |  |
| btt-skr-pro-12 | stm32f407xx | 0x8008000 | ok | ok | 31828 / 39536 / 524288 |  |
| btt-skrat-10 | stm32g0b1xx | 0x8002000 | ok | ok | 31028 / 38584 / 131072 |  |
| fysetc-spider | stm32f446xx | 0x8008000 | ok | ok | 31868 / 39612 / 524288 |  |
| fysetc-spider-22 | stm32f446xx | 0x8008000 | ok | ok | 31872 / 39620 / 524288 |  |
| ldo-leviathan-12 | stm32f446xx | 0x8000000 | ok | ok | 31760 / 39504 / 524288 |  |
| ldo-nitehawk-36 | rp2040 | 0x10004000 | ok | ok | 29616 / 37100 / 2097152 |  |
| ldo-orbitool-o2 | stm32f042x6 | 0x8000000 | ok | ok | 24780 / 24488 / 32768 |  |
| ldo-orbitool-o2s | stm32f072xb | 0x8000000 | ok | ok | 30240 / 37708 / 131072 | asks for "stm32f042x6" |
| mellow-fly-sht-36 | stm32f072xb | 0x8000000 | ok | ok | 30244 / 37696 / 131072 |  |
| mellow-fly-sht-36-v3 | atmega2560 | - | **fails** | **fails** | - / - / - | asks for "rp2040" |
| mellow-fly-sht-42 | stm32f072xb | 0x8000000 | ok | ok | 30244 / 37696 / 131072 |  |
| prusa-buddy | stm32f407xx | 0x8020200 | ok | ok | 31824 / 39556 / 524288 |  |
| prusa-einsy | atmega2560 | - | ok | ok | 97668 / 125743 / - |  |
| rpi | linux | - | ok | ok | 886648 / 1054200 / - |  |

- `mellow-fly-sht-36-v3` fails with both. Its `firmware.config` uses an option name that neither version knows, so Klipper compiles for an ATmega2560.
- The seven boards with an STM32H723 now run at 520 instead of 400 MHz. Klipper made that change. It could not be tested here.
- Some files ask for options that both versions ignore, for example a start offset under an old name on the `btt-skr-14`. Both compile the same thing.

## What depends on Klipper

Every place that was found, with the file, what it relies on, and whether that still holds.

### Web app, server, post-processor and Moonraker

Paths are relative to `src/`, or to `moonraker/components/` if they start with `moonraker/` and end in `.py`. All of this was read and compared, not run, unless a row says so. The IDs are only for reference.

**Changed, but harmless**

| ID | Where | What changed | Why it is harmless |
|---|---|---|---|
| C1 | Every status subscription (`moonraker/hooks.tsx:200,221,306`, Moonraker's `klippy_connection.py`) | `webhooks.py:10,36` encodes JSON with `msgspec` when it is installed; `scripts/klippy-requirements.txt:21` installs it on Python 3.9 and newer. It rejects types the old encoder accepted: `numpy.float64`, `None` or booleans as dictionary keys, subclasses of `float`, `int` and `str`. A rejected value shuts Klipper down (`webhooks.py:284-289`) | Run: `tests/test_status_encoding.py` encodes the status of every object after homing, bed mesh, Beacon calibration, probing and more, on three printers. All pass. Third-party modules other than Beacon were not checked. NaN and Infinity now arrive as `null` instead of invalid JSON |
| C2 | `moonraker/types.ts:86,96` | `toolhead.position` and `motion_report.live_position` can have more than four components | Types only. The code reads indexes 0 to 2 (`app/calibration/toolbars.tsx:78-80`, `focus-controls.tsx:32`). No zod schema checks coordinates |
| C3 | `app/analysis/_worker/input-shaper.ts:346-357,415-426` | `extras/shaper_calibrate.py` picks the best shaper with slightly different rules: an extra `+ .0005` margin and a special case for `zv` | The page's own choice stays valid, but can differ from Klipper's. It already differed: the page also offers `zvd` and does not normalise the spectrum |
| C4 | `app/calibration/toolbars.tsx:96-98`, `calibration/hooks.ts:289,304` | `configfile.warnings` can change while Klipper runs, which sends partial `configfile` updates without `settings` | The exception is caught and logged at `moonraker/hooks.tsx:121` |
| C5 | `server/helpers/config-generation/toolhead.ts:238-250,260-272` | Software SPI is now limited by `spi_speed` (entry 20250417). The configurator does not write `spi_speed` | The defaults are 5 MHz for the ADXL345 and 4 MHz for TMC drivers, both valid |
| C6 | G-code files passing through `server/gcode-processor` | `ACCEL_TO_DECEL` was removed from `SET_VELOCITY_LIMIT` (`toolhead.py:573-580`) | The processor never writes it and does not touch the slicer's own lines. Klipper ignores the unknown parameter, so a slicer profile that still sends it keeps the current cruise ratio |
| C7 | `server/helpers/extensions.ts` | `klippy.py` now lists untracked files in `extras`, which includes the RatOS symlinks | Log text only |

**Holds**

#### Web app

| ID | Where | Relies on | Evidence |
|---|---|---|---|
| H1 | `app/calibration/toolbars.tsx:76-82`, `focus-controls.tsx:30-34` | `motion_report.live_position[0..2]` | `extras/motion_report.py`: first three components are unchanged |
| H2 | `toolbars.tsx:84-94`, `calibration/hooks.ts:290-295` | `gcode_macro T0`, `T1`, `_VAOC` variables | `extras/gcode_macro.py` status unchanged |
| H3 | `toolbars.tsx:96-98`, `calibration/hooks.ts:289,304` | `configfile.settings.z_offset_probe`, `extruder`, `extruder1` | `configfile.py` still publishes `settings` |
| H4 | `moonraker/hooks.tsx:200,221,306` | `objects/subscribe`, `notify_status_update` | `webhooks.py`: same endpoints and subscription logic |
| H5 | `components/common/printer-state-header.tsx`, `app/page.tsx:22-24`, `hooks/useKlippyStateHandler.tsx:11-51` | `print_stats`, Klippy state events | `extras/print_stats.py`: same fields and states |
| H6 | `components/common/live-gcode-response.tsx` | Prefixes of G-code responses | `gcode.py` respond methods and `extras/respond.py` have no diff |
| H7 | `app/analysis/_worker/adxl345-stream.ts:16-27,45-160`, `zods/analysis.tsx:4-27` | `adxl345/dump_adxl345`, `lis2dw/dump_lis2dw`: header and data | `extras/adxl345.py`, `lis2dw.py`, `bulk_sensor.py`: same format |
| H8 | `adxl345-stream.ts:21`, `zods/analysis.tsx:29` | `beacon/dump_accel` | Beacon uses the unchanged webhooks API and sends plain floats |
| H9 | `app/analysis/hooks.tsx:62` | Moonraker's `/klippysocket` bridge | Same Moonraker, same socket protocol |
| H10 | `app/analysis` page: `OSCILLATE`, `M400`, `MAYBE_HOME`, `toolhead.square_corner_velocity` | Commands and one status field | `toolhead.py` get_status keeps the field. `OSCILLATE` comes from the ported RatOS module |
| H11 | `toolbars.tsx:228-541`, `calibration/hooks.ts:220`, `focus-controls.tsx:50-194` | VAOC macros and `G0`, `G90`, `G91` | `extras/gcode_move.py` keeps them |
| H12 | `app/analysis/_worker/shapers.ts`: `zv`, `mzv`, `zvd` and the minimum frequencies | `extras/shaper_defs.py` | Numerically equal |
| H13 | `app/analysis/_worker/input-shaper.ts:97-106` constants | `extras/shaper_calibrate.py:9-14` | Same values in both versions |

#### Server, CLI, API pages

| ID | Where | Relies on | Evidence |
|---|---|---|---|
| H14 | `server/helpers/klipper.ts:19,88,122` | `print_stats` query, `printer/restart`, service restart | Endpoints unchanged |
| H15 | `server/routers/index.ts:45-49`, `cli/commands.tsx:50-73` | `git describe` in the Klipper folder | Text for display, never parsed |
| H16 | `server/helpers/extensions.ts:42-61,128-131`, `server/routers/klippy-extensions.ts`, `instrumentation.ts:22-29` | Symlinks into `klippy/extras` and `klippy/kinematics` | None of the registered names exists in the v0.14.0 tree (list from `configuration/scripts/ratos-common.sh:250-282`) |
| H17 | `pages/api/debug-zip.ts` | `*.log` file names, Moonraker's G-code store | `queuelogger.py`: same names |
| H18 | `server/routers/printer.ts:490-493` | The SAVE_CONFIG marker line | `configfile.py:234`: identical text |
| H19 | `cli/commands/frontend.tsx`, `cli/commands.tsx:551-569`, `env/schema.mjs:13-16` | Folder paths and services | No Klipper API involved |

#### G-code post-processor

| ID | Where | Relies on | Evidence |
|---|---|---|---|
| H20 | `server/gcode-processor/*`, `cli/commands/postprocessor.tsx` | `START_PRINT` parameters, `T<n>` with `X Y Z`, `M104 S T`, `_ON_LAYER_CHANGE` | The command parser in `gcode.py` has no relevant diff. The processor contains no `SET_VELOCITY_LIMIT`, `SAVE_VARIABLE` or `M204` |

#### Configuration written from TypeScript

| ID | Where | Relies on | Evidence |
|---|---|---|---|
| H21 | `server/helpers/klipper-config.ts` | Stepper, extruder, printer, homing and `resonance_tester` options | Options read by about 32 modules were listed for both versions. None that is written here was removed. `minimum_cruise_ratio` is used, not `max_accel_to_decel` |
| H22 | `klipper-config.ts:561-566` | `endstop_pin: probe:z_virtual_endstop` | It is the only Z endstop written together with a probe, so the new rule against mixing (entry 20260525) is met. `:1024-1035` is the branch without a probe |
| H23 | `data/steppers.ts` presets | TMC `driver_*`, `run_current`, `sense_resistor` | `extras/tmc*.py`: options were only added |
| H24 | `config-generation/toolhead.ts:206-702` | `[mcu]`, `temperature_mcu`, `[adxl345 name]`, `[lis2dw name]`, fans, `output_pin` | Accelerometers are always named, as v0.14.0 requires. The `cycle_time` values seen are far below the new 3 s limit |
| H25 | `config-generation/ratrig-vaoc.ts:20-47`, `klipper-config.ts:366-376` | Saved variable names | All lower case, as `extras/save_variables.py:42` requires |
| H26 | `templates/` for sensorless homing, filament sensors, Beacon, chamber filter, lighting and VAOC | Their section options | Options unchanged |
| H27 | `templates/printers/*.ts` | `bed_mesh`, `z_tilt`, `quad_gantry_level`, heaters, `pause_resume`, `probe` options | Options unchanged |

#### Moonraker 71f9e67

| ID | Where | Relies on | Evidence |
|---|---|---|---|
| H28 | `moonraker/klippy_apis.py:30-40` | Klipper API endpoints | The endpoint lists of both versions are identical |
| H29 | `moonraker/klippy_connection.py` | `info` fields, `webhooks.state`, `configfile.config.virtual_sdcard.path` | `webhooks.py`: same fields |
| H30 | `job_state.py`, `history.py`, `job_queue.py`, `notifier.py`, `octoprint_compat.py` | `print_stats` fields and states | `extras/print_stats.py` unchanged there |
| H31 | `data_store.py:72-120` | `heaters.available_sensors`, `available_monitors`, `temperature`, `target`, `power`, `speed` | `extras/heaters.py` status unchanged |
| H32 | `spoolman.py:240-275` | `toolhead.position[3]` is the extruder | `toolhead.py`: the extruder is the first extra axis, so it stays at index 3 |
| H33 | `paneldue.py`, `simplyprint.py`, `power.py`, `mqtt.py` | Same objects, positions by index 0 to 3, `SET_PIN` | Unchanged |
| H34 | `update_manager/common.py` | `scripts/klippy-requirements.txt`, `scripts/install-octopi.sh` | Both files exist under the same names |
| H35 | `update_manager/git_deploy.py:366-633`, `utils/versions.py` | Parsing of `git describe` | `v0.14.0-N-gHASH` has the form it expects. Without tags it falls back to an inferred version |

Moonraker will report an unofficial remote address for our fork, as it did for RatOS's.

### Generated configuration, templates and macros

Paths are relative to `configuration/`. 778 configurations were generated with the configurator's own code, covering every printer, board, probe, extruder, hotend, thermistor, driver and motor it offers, and loaded in both versions. 668 load in both, 110 fail in both with the same error, see [the bugs](#ratos-bugs-that-have-nothing-to-do-with-the-new-klipper). Neither version printed a warning for those that load.

**Each entry of Klipper's `Config_Changes.md`**

| Entry | Used by RatOS's configuration? | Verdict |
|---|---|---|
| 20261018 `PID_CALIBRATE` results halved | `macros/calibration.cfg:18,24,44,60` | Changed, harmless. Stored PID values keep working; a new calibration gives different ones |
| 20260915 `TEMPERATURE_PROBE_CALIBRATE` | No | Not used |
| 20260525 `probe:z_virtual_endstop` rewritten, no mixing with other Z endstops | Used by all probe setups; no mix found | Loads in both. Behaviour on hardware not established |
| 20260501, 20260318 (two) eddy current probe | No | Not used |
| 20260408 `flash_can.py` moved | Only through `make flash` | Holds, see [the path](#the-path) |
| 20260214, 20250418 `STOP_ON_ENDSTOP` | No `MANUAL_STEPPER` anywhere | Not used |
| 20260207 sx1509/uc1701 | No | Not used |
| 20260109 `last_z_result` | `macros/priming.cfg:41,44` | Deprecated, see [small things](#small-things-in-the-web-apps-texts-and-types) |
| 20260109 console text of `PROBE` and others | No macro reads it | Changed, harmless. Seen in the run: "probe at 80.000,108.000 is z=" became "probe: at 52.200,96.000 bed will contact at z=" |
| 20260109 `screws_tilt_adjust` status | The section is in 4 printers; no macro reads the status | Harmless |
| 20251122 `generic_cartesian` | No | Not used |
| 20251106 coordinates, `.e` | No `.e`; only `.x/.y/.z` of `position`, `gcode_position`, `homing_origin`, `axis_minimum/maximum` | Holds |
| 20251010 one second of look-ahead | Indirectly | Not measurable offline |
| 20251003 `max_stepper_error` | No | Holds. An owner who added it must remove it |
| 20250916 EI-type shapers redefined | RatOS's default is `mzv` | Harmless; owners of `ei`, `2hump_ei`, `3hump_ei` should measure again |
| 20250811 `max_accel_to_decel`, `ACCEL_TO_DECEL` | `[printer]` option: nowhere. Parameter: `macros/overrides.cfg:280-311` converts it to `MINIMUM_CRUISE_RATIO` | Holds. Run: same velocity limits in both. RatOS configurations refused the `[printer]` option in the old version too |
| 20250721 pca9632/mcp4018 pins | No | Not used |
| 20250428 `cycle_time` at most 3 s | Largest value is 0.103 s | Holds |
| 20250417 software SPI obeys `spi_speed` | All boards with software SPI drivers or accelerometers | Changed, presumably harmless. Not measurable offline |
| 20250308 `AXIS_TWIST_COMPENSATION_CALIBRATE AUTO` | No | Not used |
| 20250131 lower-case `SAVE_VARIABLE` | All names are lower case (`load_filament.cfg`, `unload_filament.cfg`, `idex/vaoc.cfg`, `util.cfg`, `z-probe/beacon.cfg`) | Holds |

**Changes that document does not mention**

Options, parameters and limits were extracted from every module of both versions.

| Change | RatOS | Verdict |
|---|---|---|
| Options removed from modules RatOS uses | Only `max_accel_to_decel` and `max_stepper_error`, both unused | Holds |
| `bed_mesh`: `split_delta_z` minimum 0.01, no `log_points` | `printers/v-core-4*` uses 0.001 | Breaks stock v0.14.0, handled in the fork. Run: loads |
| `SET_STEPPER_ENABLE`, `STEPPER_BUZZ`, `FORCE_MOVE`, `TEMPERATURE_WAIT`, `PID_CALIBRATE` now know their valid names | `macros/overrides.cfg:189` renames `TEMPERATURE_WAIT`; `macros/unload_filament.cfg:608,612` and others | Read: holds. All the configurations with the rename load |
| `SET_KINEMATIC_POSITION` got `SET_HOMED`/`CLEAR_HOMED` | `macros/util.cfg:323,342,344` do not pass them | Holds: the default still homes all axes |
| `SET_DUAL_CARRIAGE CARRIAGE=` accepts names; status gained `carriages` | Macros use 0/1 and `carriage_1` | Holds: `carriage_0/1` stay for two carriages |
| TMC2240 `driver_slope_control` and `driver_sg4_thrs`, TMC2130/2208/2209 `driver_freewheel` get explicit defaults | All these drivers | Default 0. Harmless by reading |
| LIS3DH range and scale | Generic `[lis2dw]` sections | A bug fix in Klipper; no config change |
| STM32H723 runs at 520 instead of 400 MHz | 7 boards | Seen in the dictionaries; no config depends on it |
| `raw_data_axis=1.000,1.000,0.000_...csv` has a third number | `generate-belt-tension-graph.sh:19-20` finds it with `raw_data_axis*` | Holds. Run |
| Pin and bus names in the firmware | 48 of 49 boards compared | None disappeared. mellow-fly-sht-36-v3 has no firmware of its own in either version |

**Commands.** 338 command names were extracted from the macros. The set of commands known to the loaded configurations is identical in both versions (489), so no command went away and no RatOS macro name collides with a new one.

**Status fields.** All objects of five configurations (V-Core 4 IDEX, V-Core 4.1 Hybrid, Voron 2.4, an EBB36 with a smart filament sensor, BLTouch on V-Minion) were compared. No field that a macro reads disappeared. New: `axis_map`, `extra_axes`, `last_probe_position`, `carriages`, `idle_timeout`, `skew_correction`. `screws_tilt_adjust.results` starts as a dictionary instead of a list.

**Settings.** For the 668 configurations that load, the values Klipper uses were compared (without macros). Only new options with their defaults, and the missing `max_stepper_error`, differ.

**Macros.** 53 steps were run on 125 configurations in both versions, among them homing, `Z_TILT_ADJUST`, `QUAD_GANTRY_LEVEL`, bed mesh, probing, `PROBE_CALIBRATE`, filament loading and unloading, pause and resume, `START_PRINT` and `END_PRINT`.

- 81 ran the whole list, nearly always with 49 of 53 steps free of errors. Positions, homed axes, velocity limits and errors are the same in both versions, apart from rounding in the text of one error.
- 19 have a Beacon without a calibration and do not home in either version. The main tests cover Beacon on the V-Core 4 and 4.1 with a simulated one.
- 6 have a Euclid or Klicky probe, which the simulation cannot stow. They stop at the first homing in both.
- 2 are V-Core 3 IDEX, which stop at a startup macro in both, because the test cannot run RatOS's version script.
- 17 do not load in either version.
- `printer.probe.last_z_result`, which the priming macros read, has the same value in both.

**Files no setup includes.** 248 `.cfg` files are left over from older RatOS versions or meant to be included by hand. Each was put into a configuration and loaded: 129 load in both versions, 119 fail in both with the same error, mostly because they need other files.

**What was loaded**

| Item | Offered | Loaded in both versions | Never loaded in either |
|---|---|---|---|
| Printers | 17 | 16 | prusa-mini |
| Printer sizes with default hardware | 41 | 39 | prusa-mk3s-255, prusa-mini-180 |
| Control boards | 31 | 27 | prusa-buddy, btt-skr-14, btt-skr-14-turbo, btt-manta-e3ez |
| Toolboards | 17 | 15 | mellow-fly-sht-36-v3, btt-sb-2209-10-rp |
| Probes | 7 | 7 | |
| Extruders / hotends / thermistors | 18 / 14 / 9 | all | |
| Stepper drivers / motors | 20 / 13 | all | |

Limits of these numbers:

- An item counts as loaded if at least one of its configurations loads.
- Klipper stops at the first error. The 110 failing configurations were tried again with that error worked around: 71 then load in both versions, 39 fail in both with the same next error.
- ay-caramba and ldo-orbitool-o2 were loaded before patch 0012, with dictionaries built without linking.
- mellow-fly-sht-36-v3 used the dictionary of another RP2040 board.
- Beacon was simulated.
- Five more combinations were refused by the generator itself.

`printers/initial-setup.cfg` (the configuration before setup) was run separately and loads in both.

**Graph scripts.** All five were run in the printer's Debian 11 image with both Klipper versions and with measurement files written by either. With patch 0009, v0.14.0 makes the same number of graphs as the old version (8 IDEX, 3 single-toolhead), also from old files. `klipper-fork-migration.sh` is run by `tests/test_migration.sh`.

**Extensions.** No file in `configuration/klippy`, nor `beacon.py`, has the name of a file in v0.14.0's `klippy/extras` or `klippy/kinematics`.

**Python packages.** `klippy/requirements.txt` holds only `pygam==0.9.1`. It is installed together with v0.14.0's requirements in the project's Python 3.9 environment (numpy 1.26.4, scipy 1.11.4, msgspec 0.19.0), which ran all of the above. New in Klipper: `msgspec`, optional, for Python 3.9 and later. Installation on a printer was not tried.

## Problems that need more than a patch

### IDEX with values in `[input_shaper]`

Klipper v0.14.0 refuses to start when a printer has `[dual_carriage]` and a shaper is set in `[input_shaper]`: "Input shaper parameters cannot be configured via [input_shaper] section with dual_carriage(s) enabled". Run with a V-Core 3 IDEX and a V-Core 4 IDEX: both load in the old version and fail in the new one.

RatOS leaves the section empty and keeps the values in `variable_shaper_…` of its macros. It also replaces `SHAPER_CALIBRATE` on IDEX. So only owners who added values themselves are affected. They have to move them and empty the section, also in the saved part at the end of `printer.cfg`. Dropping the values automatically would hide a change of the printer's behaviour, so there is no patch.

### Realtime Analysis

`src/app/analysis/_worker/shapers.ts` has its own copy of Klipper's shaper formulas. Klipper changed three of them (`docs/Config_Changes.md`, 20250916). The page still works, but at 60 Hz and a damping ratio of 0.1 it recommends too much acceleration: 2.3% for `ei`, 4.9% for `2hump_ei`, 9.7% for `3hump_ei`. `zv`, `mzv` (RatOS's default) and `zvd` are right.

What to change in `shapers.ts`: replace `getEiShaper`, `get2HumpEiShaper` and `get3HumpEiShaper` with the versions in `klippy/extras/shaper_defs.py` of v0.14.0, including the helper `_get_shaper_from_expansion_coeffs`. Worth doing once the fork has its own build of the web app. Until then, take shaper values from Klipper's own graphs.

### Small things in the web app's texts and types

- `src/templates/printers/v-core-3-idex.ts:117`, `v-core-4-idex.ts:145`, `v-core-4-1-idex.ts:146` tell IDEX owners to run `SHAPER_CALIBRATE`, which RatOS refuses there. They should name `GENERATE_SHAPER_GRAPHS`.
- `configuration/macros/priming.cfg:41,44` reads `printer.probe.last_z_result`. Klipper calls it deprecated; the value is still the same. The later replacement is `last_probe_position.z` **without** subtracting the offset.

## Not checked

- Anything on real boards and motors: software SPI speed, stallguard levels, probing accuracy, timing, heaters, the 520 MHz clock of the STM32H723.
- Flashing of boards other than the Octopus v1.1, the EBB42 v1.2 and the Raspberry Pi. They were compiled. Which tool each of them uses was compared between the versions, not run.
- Macros of the V-Core 3 IDEX. Its configurations were loaded. The V-Core 4 IDEX is covered by the main tests.
- Stowable probes (Euclid, Klicky): the simulation cannot stow them, homing stops in both versions with the same message.
- `PRIME_BLOB` stops in both versions, because the simulated probe always triggers at the end of the move.
- Third-party parts named in `moonraker.conf` (KlipperScreen, timelapse, linear movement analysis), and Moonraker itself against a running v0.14.0. Moonraker was compared by reading.
- The web pages in a browser. What they ask Klipper for was compared by reading.
- `ratos-update.sh` as a whole. The migration part is tested, the rest needs `systemctl` and the network.

## RatOS bugs that have nothing to do with the new Klipper

Found on the way, the same with both versions. Not fixed unless a patch is named. "Run" means it was seen, the rest was read.

**Flashing**

| Where | Problem | How known |
|---|---|---|
| `src/scripts/flash-path.sh`, `configuration/scripts/flash-path.sh`, `src/scripts/dfu-flash.sh` | Success means that the device is there after five seconds. The result of `make flash` is not looked at. **Fixed by patch 0013** | Run |
| `configuration/boards/rpi/flash.sh` | Always ends without an error, and a failed compilation is not noticed either: `ratos flash` reports the Raspberry Pi as flashed in any case. **Fixed by patch 0013** | Run |
| `configuration/boards/mellow-fly-sht-36-v3/firmware.config` | Compiles for an ATmega2560 | Run |
| `src/scripts/flash-path.sh` | If the device is not there, it exits without starting Klipper again. **Fixed by patch 0014** | Run |
| `src/scripts/flash-path.sh`, `dfu-flash.sh`, `klipper-compile.sh` | `exit` without a code when not run as root, so the caller sees success. **Fixed by patch 0014** | Run |

**Generated configuration.** All run. Whether the wizard offers each of these combinations was not checked; the generator accepts them.

| Configurations | Error | Source |
|---|---|---|
| 26 + 13 with the "generic-inverted" filament sensor, on control boards and toolboards | `Invalid pin description '!^PC2'`; `Unknown pin chip name '^toolboard_t0'` | The pull-up sign is written after the inversion sign |
| 18 with btt-skr-14 and -turbo | `Pin 'ADC_TEMPERATURE' is not a valid pin name` | `src/server/helpers/klipper-config.ts:452-455`; LPC176x has no such sensor |
| 7 with mellow-fly-sht-36-v3 | `Unknown spi_bus 'spi1'` | Board definition names an STM32 bus on an RP2040 |
| 7 with prusa-mini / prusa-buddy | `Section 'fan part_cooling_fan' is not a valid config section` | `src/templates/printers/prusa-mini.ts:125` |
| 6 with btt-sb-2209-10-rp | `pin gpio14 used multiple times` | Not traced |
| 5 with prusa-einsy / prusa-buddy and other printers | `Pin 'null' is not a valid pin name` | Missing pins are written as `null` |
| 5 + 1 with btt-manta-e3ez | `PB11 used multiple times`; `PB2` alias clash | Software SPI pins equal heater pins in the board definition |
| 4 with prusa-mk3s, default hardware included | `stepper_spi_mosi_pin is an alias for stepper_spi_miso_pin` | `src/server/helpers/klipper-config.ts:732-750`: an extruder driver on the control board ignores its hardware SPI bus |
| 4 + 1 with mellow-fly-sht-36/-42 and orbiter sensors, btt-manta-m8p-20 with the filter fan | `PA8` / `PE4 used multiple times` | Pin assignments of the boards |
| 4 with ldo-orbitool-o2 (2-pin, pt1000, bltouch, superpinda cases) | `shutdown value must be 0.0 or 1.0 on soft pwm` | Not traced |
| 2 with LDO-2240-UART, sensorless | `tmc virtual endstop requires diag pin config` | `klipper-config.ts:222` writes `diag_pin`; a TMC2240 needs `diag0_pin` or `diag1_pin` |
| 1 each | btt-skr-pro-12 and btt-manta-m4p-22 with SPI drivers (wrong pins); ldo-nitehawk-36 with a generic filament sensor (`PA3` on an RP2040); prusa-buddy with a toolboard (missing `quirks-toolboard.cfg`, included at `klipper-config.ts:819`); IDEX without accelerometer (`SHAPER_CALIBRATE` not found, `macros/idex/idex_is.cfg:9-10`); nozzle 1.8; no probe and no Z endstop | |

The generator also refuses: BLTouch on ldo-orbitool-o2s, ldo-nitehawk-36 and ay-caramba (no control pin), an inductive probe on ldo-orbitool-o2s (no probe pin), a dedicated 4-pin hotend fan on any toolboard, and a dedicated 4-pin controller fan on prusa-einsy, prusa-buddy and btt-manta-m8p-20.

**Web app and server.** All read, not reproduced. Paths relative to `src/`.

| Where | Problem |
|---|---|
| `zods/moonraker.tsx:16`, `moonraker/types.ts:73`, `components/common/printer-state-header.tsx:89`, `app/page.tsx:148`, `server/helpers/klipper.ts:70` | Spelled `canceled`; Klipper says `cancelled` in both versions. The UI never shows its cancelled style. On the server the parse fails, an error is logged and the state becomes `error`, so a restart still goes ahead |
| `moonraker/hooks.tsx:215` | The condition is inverted (`== null`), so unsubscribing never happens |
| `moonraker/hooks.tsx:457` | `ts-deepmerge` 7.0.0 joins arrays and lets `undefined` overwrite values by default. A partial update can blank a displayed value |
| `app/analysis/macros/[id]/recordings/[runId]/input-shapers.tsx:184` | `100 - vibrs` treats a fraction as a percentage, so the text always says about 99-100% reduction. The table above it multiplies by 100 correctly |
| `app/analysis/_worker/input-shaper.ts:303` | Progress is stored under the frequency first and under the index later, so the percentage is off |
| `app/analysis/_worker/index.ts:229-234` | The same null check twice; the second was probably meant for another variable |
| `zods/analysis.tsx:29` | Beacon can send `None` for a clipped sample (`beacon.py:4026`). The schema rejects the whole packet |
| `server/helpers/metadata.ts:315-335` | `stripDriverSections` sets its flag and clears it on the same line, so it removes nothing |
| `app/historyTable.tsx:34` | The thumbnail URL ends in `?timestamp=[object Object]` |
| `cli/commands/postprocessor.tsx:190-216` | The timeout check compares with 10 attempts, but the loop allows 100. A real timeout is not reported, and a file that settles on exactly the tenth attempt is reported as still being written |
| `server/routers/index.ts:54` | `statSync` throws if `/etc/ratos-release` is missing, so the fallback to `/etc/RatOS-release` is never used |
| `pages/api/debug-zip.ts:48-54` | `stat` follows symlinks, so the symlink branch never runs |
| `config-generation/toolhead.ts:180,186` | The Y endstop errors talk about the X endstop |
