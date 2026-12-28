# fix(flash): start Klipper again if the board is not there

> Not part of the PR text: post it only after the fork has run on the printer, and first replace the last sentence with what was seen there.

Branch: `fix/klipper-stopped-after-flash`, from `v2.1.x-development`

`src/scripts/flash-path.sh` stops Klipper and then checks whether the device is there. If it is not, the script exits and Klipper stays stopped until it is started by hand or the printer is restarted. This happens when a board drops off USB between compiling and flashing.

**The change:** start Klipper before that exit. The other exits after Klipper is stopped already do it, in `dfu-flash.sh`, `configuration/scripts/flash-path.sh` and `boards/rpi/flash.sh` too.

The second part is the same kind of line. `flash-path.sh`, `dfu-flash.sh` and `klipper-compile.sh` give up with a plain `exit` when they do not run as root, the first two also when no device is given. That passes on the status of the `echo` before it, so the caller sees success. They now use `exit 1`, as `configuration/scripts/flash-path.sh` does.

**How to reproduce:** with Klipper running,

    sudo ~/ratos-configurator/app/scripts/flash-path.sh /dev/RatOS/missing
    systemctl is-active klipper

**Testing:** the scripts were run in a Debian 11 container with a stand-in for the services. Before the change Klipper stays stopped, with it Klipper runs again. Not run with the real systemd.

**Background:** I maintain [a fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment) that runs RatOS 2.1.x on Klipper v0.14.0. This change was made for it, but it does not depend on the new Klipper and fixes the same problem in RatOS as it is. The branch is based on `v2.1.x-development` and contains nothing else from the fork.

**Use of AI:** I used Claude Code to find the cause, write the fix and draft this text. The bug was reproduced and the fix checked in a container, as described above. On my printer: not tested.
