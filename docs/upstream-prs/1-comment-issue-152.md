I had the same `AttributeError` on my V-Core 4 IDEX in May 2026, with vanilla Fluidd open while Klipper was starting, and [wrote about it on Discord](https://discord.com/channels/582187371529764864/1276343953452564512/1504005524042158117) then. I think it is worth keeping this issue open: the bug is still in `v2.1.x-development`, it just depends on timing.

**Cause:** your analysis is right. `gm_calculate_printable_area` is only set in the `klippy:connect` handler. If a client asks for the status of the `ratos` object before that, while Klipper is still connecting to the boards, `get_status()` raises an exception and Klipper stops. Fluidd subscribes to all printer objects, so it can trigger this. If nobody asks that early, nothing happens, which may be why the crash went away for you.

There is a second one behind it: `fastconfig` also raises an exception when its status is requested that early. With only `ratos.py` fixed, Klipper still stops, just with a different error.

**Fix:** until Klipper has connected, `ratos` reports the safe home position as not known yet, and `fastconfig` returns an empty status. After startup nothing changes. I made it for [my fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment), which runs RatOS 2.1.x on Klipper v0.14.0. RatOS as it is has the same crash, so I will open a pull request with just this fix.

**How it was checked:** offline, with RatOS's Klipper in batch mode and my printer's config, by subscribing to the objects before `klippy:connect`. Without the fix Klipper stops with the error from this issue. With it, Klipper starts and the client gets the right safe home position. I did not test with a real Fluidd and Moonraker.

Until then, opening Fluidd only after Klipper has started avoids the crash.

**Use of AI:** I used Claude Code to trace the cause, write the fix and draft this text. The bug was reproduced and the fix checked by running Klipper offline, as described above. On my printer I saw the crash itself; the fix is not tested there.
