# A failed flash is reported as successful

> Posted on 2026-12-29 as [issue 161](https://github.com/Rat-OS/RatOS-configurator/issues/161). The fix is in [flash-1-false-success.md](flash-1-false-success.md), its pull request comes later.

## What happened

When `make flash` fails without touching the board, RatOS still reports the board as flashed. The board keeps its old firmware, and after a Klipper update the first sign of it is a protocol error in Klipper.

`flash-path.sh` (both copies) and `dfu-flash.sh` ignore the result of `make flash`. They wait five seconds and call it a success if the device is there. A board that was never touched is there too.

`boards/rpi/flash.sh` never fails: it ends with the status of `popd`. So `ratos flash` reports the Raspberry Pi as flashed even if its firmware did not compile.

## What did you expect to happen

An error when the firmware was not written, on the hardware page and in `ratos flash`.

## How to reproduce

This breaks the build on purpose, so nothing is written to the board. It needs a connected board that has been compiled for before. Klipper is stopped and started again, so not during a print.

```bash
ls /dev/RatOS    # pick a board
echo '#error test' >> ~/klipper/src/sched.c
sudo ~/ratos-configurator/app/scripts/flash-path.sh /dev/RatOS/<board>; echo "exit code: $?"
sudo ~/ratos-configurator/configuration/boards/rpi/flash.sh; echo "exit code: $?"
git -C ~/klipper checkout src/sched.c
```

The first script ends with

```
src/sched.c:361:2: error: #error test
make: *** [Makefile:65: out/src/sched.o] Error 1
Flashing successful.
exit code: 0
```

and the second one with the same compiler error and `exit code: 0`.

A build error is just the easiest way to show it. The scripts do the same when flashing itself fails and the board is running its old firmware, for example because it did not enter its bootloader.

## Additional information

**Where I saw it:** with the unmodified scripts of `v2.1.x-development` (9a820c03) and Klipper 2817b348, in a Debian 11 container with a simulated EBB42 v1.2. I found this by reading the scripts while preparing a Klipper update, not through a failed flash on my printer.

**Fix:** I have [a patch](https://github.com/Obramko/ratos-klipper-update/blob/main/configurator/patches/0013-Flashing-report-success-only-if-the-firmware-was-wri.patch) that also looks at the result of `make flash`. `dfu-util` can end with an error although the firmware was written, and the patch allows for that. With it I flashed an Octopus v1.1, two EBB42 v1.2 and the Raspberry Pi on my V-Core 4 IDEX: all were reported as successful, and Klipper shows the new version on each of them. The failing case was only tested with simulated boards.

[As suggested on Discord](https://discord.com/channels/582187371529764864/859890291591217162/1587423008077910108), this is only an issue for now. I can open a pull request if you want one.

**Background:** I maintain [a fork of the configurator](https://github.com/Obramko/ratos-klipper-update) that runs RatOS 2.1.x on Klipper v0.14.0. The bug does not depend on that, RatOS as it is has it too.

**Use of AI:** I used Claude Code to find the cause, write the patch, run the tests in the container and draft this text.
