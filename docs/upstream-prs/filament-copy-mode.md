# fix(macros): refuse to load or unload filament in copy and mirror mode

> Not part of the PR text: post it only after the fork has run on the printer. The issue comes first, its text is at the end. Replace the places marked **[PRINTER: …]** in both with what was seen there.

Branch: `fix/filament-in-copy-mode`, from `v2.1.x-development`

In copy and mirror mode both extruder motors are synced to T0. `LOAD_FILAMENT` and `UNLOAD_FILAMENT` refuse these modes, for example with "Loading filament in Copy or Mirror mode is not supported! Select single mode to proceed.", but only while a print is paused. Without a paused print they run:

| Command in copy mode | Motor of T0 | Motor of T1 | Console |
|---|---|---|---|
| `LOAD_FILAMENT TOOLHEAD=0` | turns | turns too, even if T1 is cold | Filament load routine for T0 complete |
| `LOAD_FILAMENT TOOLHEAD=1` | – | – | Filament load routine for T1 complete |
| `UNLOAD_FILAMENT TOOLHEAD=0` | turns | turns too, even if T1 is cold | T0 filament unloading completed |
| `UNLOAD_FILAMENT TOOLHEAD=1` | – | – | T1 filament unloading completed |

**The change:** both macros check the mode first, whether a print is paused or not. The message is the same as before, and nothing heats or moves.

**What stays the same**

- Single mode, and printers without IDEX.
- Runout, clog and `M600` during a copy or mirror print. `PAUSE` switches to single mode before the filament is unloaded.
- Inserting filament in copy or mirror mode. `_ON_TOOLHEAD_FILAMENT_SENSOR_INSERT` already refuses it with the same message.

**What also changes**

- The button of a filament sensor calls `UNLOAD_FILAMENT`, so in copy and mirror mode it now shows the message too.
- After `M18` in copy mode the printer is not homed, but still in copy mode. The macros used to switch to single mode there and worked. Now they show the message. `M84`, which RatOS uses itself, already switches to single mode, so filament can be changed after it as before.

**Testing:** Klipper was run offline in batch mode with a V-Core 4 500 IDEX config, and the steps of each motor were counted. Both macros, both toolheads and both modes: the message appears and no motor turns. The macros in single mode, after a pause in copy and mirror mode, and on a V-Core 4 without IDEX give the same moves and messages as before, and so does `M600`. On a printer: **[PRINTER: what was seen there, or "not tested".]**

**Background:** I maintain [a fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment) that runs RatOS 2.1.x on Klipper v0.14.0. This change was made for it, but it does not depend on the new Klipper and fixes the same problem in RatOS as it is. The branch is based on `v2.1.x-development` and contains nothing else from the fork.

**Use of AI:** I used Claude Code to trace the cause, write the fix and draft this text. The bug was reproduced and the fix checked by running Klipper offline in batch mode with my V-Core 4 IDEX config. On my printer: **[PRINTER: what was seen there, or "not tested".]**

---

# The issue

Title: `LOAD_FILAMENT and UNLOAD_FILAMENT report success in copy and mirror mode without moving the filament`

**What happened**

In copy or mirror mode, with no print paused, `LOAD_FILAMENT TOOLHEAD=1` ends with "Filament load routine for T1 complete, please check that the filament was loaded correctly.", but the extruder of T1 does not turn. With `TOOLHEAD=0` both extruders turn, although T0 is the only one that is heated for it. `UNLOAD_FILAMENT` does the same.

While a print is paused, both macros refuse these modes with a clear message. Outside a pause that check is skipped.

**[PRINTER: what was seen there.]**

**What did you expect to happen**

The same message as during a pause: "Loading filament in Copy or Mirror mode is not supported! Select single mode to proceed."

**How to reproduce**

On an IDEX printer, with no print running and no filament loaded in T1:

    G28
    IDEX_COPY
    LOAD_FILAMENT TOOLHEAD=1

**Additional information**

I have a fix and can open a pull request. I found this while working on [my fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment), which runs RatOS 2.1.x on Klipper v0.14.0. The bug does not depend on that, RatOS as it is has it too.

**Use of AI:** I used Claude Code to trace the cause and draft this text. The bug was reproduced by running unmodified RatOS offline with my V-Core 4 IDEX config and counting the steps of each motor.
