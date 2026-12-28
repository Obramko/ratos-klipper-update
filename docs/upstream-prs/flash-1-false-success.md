# fix(flash): report success only if the firmware was written

> Not part of the PR text: post it only after the fork has run on the printer, and first replace the last sentence with what was seen there.

Branch: `fix/flash-false-success`, from `v2.1.x-development`

A board can be reported as flashed although nothing was written to it. `flash-path.sh` (both copies) and `dfu-flash.sh` run `make flash`, wait five seconds, and call it a success if the device is there. If flashing fails before anything is written, the board starts its old firmware again and the device is there too. After a Klipper update, the first sign is then a protocol error in Klipper.

`boards/rpi/flash.sh` never fails at all: it ends with the status of `popd`. `ratos flash` reports the Raspberry Pi as flashed even if its firmware did not compile.

**The change:** the scripts also look at the result of `make flash`. The device still has to come back as well.

The exit code alone is not enough. `dfu-util` often ends with an error although the firmware is written, because the board restarts while `dfu-util` is still asking it for its status. In `dfu-util` 0.9, the version in Debian 11, the line `File downloaded successfully` is printed after the board has accepted the last block and before it is told to leave DFU mode. So an error counts as success if that line is there.

The second attempt through DFU mode works as before. If the board is back but the firmware was not written, the output now says so:

    The device is there, but there is no sign that the firmware was written.
    Flashing failed.

**How to reproduce:** make `dfu-util` fail before it writes, for example by putting a script named `dfu-util` that only does `exit 74` first in the path of `sudo`, then flash a connected board on the hardware page. It reports success. This way of reproducing it was not tried on a printer.

**Testing:** the configurator's own server code (`flashAllConnected`, `flashViaPath`, `dfuFlash`) and the real scripts were run in a Debian 11 container with a simulated Octopus v1.1, two EBB42 v1.2 and the Raspberry Pi. `dfu-util`, `lsusb` and the services were replaced by stand-ins.

| Case | Before | After |
|---|---|---|
| `dfu-util` refuses, the board runs its old firmware | success | error |
| The firmware of the Raspberry Pi does not compile | success | error |
| Written, `dfu-util` ends with an error afterwards | success | success |
| Flashing breaks off, the board stays in DFU mode, second attempt | success | success |

**Not covered:** the three boards that are flashed through the SD card have their own `flash.sh`, which already looks at the result.

**Background:** I maintain [a fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment) that runs RatOS 2.1.x on Klipper v0.14.0. This change was made for it, but it does not depend on the new Klipper and fixes the same problem in RatOS as it is. The branch is based on `v2.1.x-development` and contains nothing else from the fork.

**Use of AI:** I used Claude Code to find the cause, write the fix and draft this text. The bug was reproduced and the fix checked with simulated boards, as described above. On my printer: not tested.
