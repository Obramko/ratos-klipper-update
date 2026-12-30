# Spoolman with two toolheads

**How to use it: [USAGE.md](../USAGE.md#-spoolman-with-two-toolheads).** This page is the background: how it works, what else was considered, and what was tested.

Researched, decided and written on 2026-12-29. Tested offline. Published on 2026-12-30 and set up on the owner's printer the same evening: changing the toolhead switches the spool there, counting is not tested yet. The questions: how to charge the right spool after a tool change, and how to charge both spools in COPY and MIRROR mode, where both extruders feed at once.

## Short answer

- **Today:** RatOS never tells Moonraker about a tool change. Moonraker charges everything to the one spool that is active, whichever toolhead prints. In COPY and MIRROR it counts one of the two extruders, so half of the filament is missing.
- **`T0` and `T1` are g-code macros**, not commands registered in Python. The practical result is still what the owner said: `rename_existing` in `[gcode_macro T0]` stops Klipper from starting. There are ways around it, but `T0`/`T1` are the wrong place for a hook anyway, because RatOS changes the toolhead in many places without them.
- **The active spool is switched by a macro** that calls `SET_ACTIVE_SPOOL`, the way Moonraker's and Fluidd's documentation describe it. RatOS had no place for that call, so our fork has a user hook for it, called whenever an extruder is activated (patch 0017).
- **COPY and MIRROR are not solved by that,** because Moonraker has one active spool. Klipper's status shows which extruder's motion each motor follows, so a small Moonraker component of our own charges the second spool (patch 0018).

## Versions and evidence

| Code | Commit | Referred to as |
|---|---|---|
| Rat-OS/RatOS-configurator, `v2.1.x-development` | `9a820c03` | paths starting with `configuration/` or `src/` |
| Our Klipper, v0.14.0 with patches | `74a002d5` | "Klipper" |
| Arksine/moonraker pinned by RatOS (0.9.3, 2024-09-05) | `71f9e67` | "pinned Moonraker", the one RatOS installs |
| Arksine/moonraker, master | `43264ce` | "current Moonraker"; line numbers are from here |
| Our Fluidd, on top of 1.39.0 | `47b8476f` | "Fluidd" |

**[run]** marks what was run offline in Klipper's batch mode, on the ported stack with the owner's printer configuration. The component was run in the pinned Moonraker, see [section 7](#7-tests). Everything else was read in the source. No printer and no real Spoolman server took part.

## 1. How a tool change works in RatOS

### `T0` and `T1`

The configurator generates both macros into `RatOS.cfg` (`src/server/helpers/config-generation/toolhead.ts:690-699`). Each only passes its parameters on to `_SELECT_TOOL`, which is also a macro (`configuration/macros/idex/toolheads.cfg:27`). RatOS's Python modules register no `T0`, `T1` or tool change command.

```
T0 / T1                     RatOS.cfg, generated
└ _SELECT_TOOL              toolheads.cfg:27     swaps the number if toolheads are remapped (:41-46)
  ├ _TOOLCHANGE             toolheads.cfg:306    parks, shifts, applies offsets, ACTIVATE_EXTRUDER
  └ _TOOLHEAD_STANDBY + _TOOLHEAD_WAKEUP  :173, :213   with standby temperature or purging, ACTIVATE_EXTRUDER
```

What can be overridden from `printer.cfg`:

| Attempt | Result |
|---|---|
| `rename_existing` in `[gcode_macro T0]` | Klipper does not start: `Existing command 'T0' not found in gcode_macro rename` **[run]**. Klipper merges sections of the same name, so there is only one macro and nothing left to rename |
| `gcode:` in `[gcode_macro T0]` | Replaces RatOS's code, which then has to be copied and kept up to date |
| `rename_existing` in `[gcode_macro t0]`, lower case | Works **[run]**: a different section, the same command. It relies on a side effect of Klipper, and frontends then list a second tool macro |
| The same with `[gcode_macro _select_tool]` | Works **[run]** and also catches RatOS's internal tool changes |
| `rename_existing` in `[gcode_macro ACTIVATE_EXTRUDER]` | Works **[run]**. This is a command registered in Python, so it is the normal use of `rename_existing` |

RatOS has no user hook for tool changes. `configuration/macros/user-hooks.cfg` has hooks for the start and end of a print, print features, idle timeout and purging. A user redefines such an empty macro in `printer.cfg`. That is the pattern the owner has in mind, and RatOS already uses it.

### Changes that do not go through `T0`/`T1`

| What | How it changes the toolhead | Where |
|---|---|---|
| Homing | `_IDEX_SINGLE`, `_SELECT_TOOL`, then back to COPY or MIRROR | `configuration/homing.cfg:35-68` |
| Start of a print | `_SELECT_TOOL`, `_IDEX_COPY`, `_IDEX_MIRROR` | `configuration/macros.cfg:422, 768-778, 873, 944-950` |
| Priming | `_SELECT_TOOL` for each toolhead, or both in COPY or MIRROR | `configuration/macros.cfg:1123-1138, 1237-1239`, `macros/priming.cfg:438-485` |
| Pause | `_IDEX_SINGLE` for parking, after saving mode and toolhead | `configuration/macros.cfg:135` |
| Resume | `_IDEX_COPY`, `_IDEX_MIRROR` or `_SELECT_TOOL` with the saved toolhead | `configuration/macros.cfg:211-223` |
| Cancel | `CANCEL_PRINT` runs `END_PRINT`, which parks (`_IDEX_SINGLE`) | `configuration/macros.cfg:254-262`, `macros/parking.cfg:51` |
| VAOC | `IDEX_SINGLE`, `_SELECT_TOOL`, bare `SET_DUAL_CARRIAGE` | `macros/idex/vaoc.cfg:212-245, 297, 405` |
| Load, unload, cold pull | **`ACTIVATE_EXTRUDER` directly**, then back | `macros/load_filament.cfg:146, 162`, `macros/unload_filament.cfg:152, 175, 582` |
| Joining spools after a runout | **`ACTIVATE_EXTRUDER` directly** to purge, then `RESUME TOOLHEAD=` | `macros/idex/idex.cfg:555-569` |
| Motors off, shaper tests, Beacon | `_IDEX_SINGLE INIT=1`, `_SELECT_TOOL` | `macros/overrides.cfg:27`, `idex_is.cfg`, `z-probe/beacon.cfg` |

So there are three doors: `_SELECT_TOOL`, the `_IDEX_*` mode macros, and `ACTIVATE_EXTRUDER` on its own. The last one is behind the first two as well: every change of the active extruder ends in `ACTIVATE_EXTRUDER`. Turning COPY or MIRROR on and off is a separate step, `SYNC_EXTRUDER_MOTION`.

Two traps:

- With `REMAP_TOOLHEADS`, `T0` in the file selects the right toolhead. A hook in `T0` would charge the wrong spool. The active extruder is always the real one.
- Every tool change with a toolshift puts the carriages into COPY for a moment to move both (`toolheads.cfg:458, 467, 521, 533`). So `dual_carriage.carriage_1 == COPY` does not mean that two extruders feed.

## 2. How Moonraker counts filament

`moonraker/components/spoolman.py`:

- It keeps **one** spool id in its database (`:120-123`), set by `POST /server/spoolman/spool_id` or by the remote method `spoolman_set_active_spool`. `SET_ACTIVE_SPOOL` is not built in: it is a macro from Moonraker's documentation that calls this method. The owner's configuration does not have it.
- It subscribes to `toolhead.position` and `toolhead.extruder` (`:241-243`) and charges only what goes beyond the highest E position so far (`:262-275`). So a retraction and its return are not counted twice. Klipper sends these values four times a second.
- When the active extruder changes, it starts again from the new extruder's position (`:269-271`). **It does not change the spool.**
- Every 5 seconds it sends the sum per spool to Spoolman as `use_length` (`:297-334`). If Spoolman does not answer, the sums wait in memory.
- It counts all feeding: prints, purging, loading by hand. It counts what was commanded, not what really came out.

What the extruders report **[run]**:

| Step | `toolhead.extruder` | E | `extruder1.motion_queue` | Motors that turned |
|---|---|---|---|---|
| T0 feeds 20 mm | `extruder` | 20 | `extruder1` | left |
| T1 feeds 30 mm | `extruder1` | 30 | `extruder1` | right |
| back to T0 | `extruder` | 20 | `extruder1` | |
| COPY, 40 mm | `extruder` | 60 | **`extruder`** | **both, the same number of steps** |
| MIRROR, 10 mm | `extruder` | 70 | **`extruder`** | **both, the same number of steps** |
| `IDEX_SINGLE`, then T1 | `extruder1` | 30 | `extruder1` | |

Each extruder keeps its own E position. In COPY and MIRROR the right motor follows the left one's queue, and the right extruder's own position stands still. `motion_queue` says exactly when that is so.

What Spoolman gets today:

| Print | Recorded |
|---|---|
| One toolhead | right, if the active spool is the one on that toolhead |
| Two colours | the total is right, but all of it goes to one spool |
| COPY or MIRROR | half, on one spool |

## 3. What the frontends do

`variable_spool_id` in a tool macro is a convention of Fluidd and Mainsail. Moonraker and RatOS do not read it.

- **Fluidd**, ours and vanilla alike, lists every macro with this variable in its Spoolman card. Choosing a spool sends `SET_GCODE_VARIABLE ... VARIABLE=spool_id` and `SAVE_VARIABLE VARIABLE=t0__spool_id`. If the tool's `active` variable is set, it also makes the spool the active one (`src/components/widgets/spoolman/SpoolSelectionDialog.vue`, `handleSelectSpool`).
- In COPY and MIRROR RatOS sets `active` on **both** tools (`idex.cfg:227-228, 306-307`), so the spool chosen last becomes the active one, even if it is on the right toolhead.
- The dialog before a print, in vanilla, asks for one spool and sets only the active spool, not the tool's variable. With the hook of section 5 that choice was replaced at once. Our Fluidd has [a dialog for both toolheads](#the-dialog-before-a-print) on IDEX printers.
- After a Klipper restart the variables are `None` again. Fluidd's documentation has a `delayed_gcode` that restores them. In the owner's `printer.cfg` the variables are on and that block is commented out, so the choice is saved but not restored.
- Our Fluidd compares the filament type and the remaining length per tool before a print, in the same dialog.
- Other clients read the same variable and the same saved values, so a design should keep both.

### The dialog before a print

Written on 2026-12-30 in our Fluidd, published in `v1.39.0-ratos.2`. It shows the spool of T0 and of T1 as the macros have them. **Change** opens Fluidd's usual spool dialog, with its search and QR scanner.

**It opens** for prints started in Fluidd, also with Reprint, when all of these are true. In every other case Fluidd does what it did before.

- The printer has `[dual_carriage]`.
- `T0` and `T1` both have the variable `spool_id`.
- Spoolman is connected, and its dialog before a print is switched on in Fluidd's settings.
- There is no AFC, and no MMU that is switched on.

**Print** does three things, one after the other. If one fails, the print does not start and the dialog stays open.

1. Writes `spool_id` of the toolheads that were changed, and `t<n>__spool_id` when the printer has `[save_variables]`.
2. Makes the spool of the active toolhead the active one, if it is not already.
3. Starts the print.

**Warnings** stand in the row of the toolhead, and the button becomes "Print anyway":

| Warning | When |
|---|---|
| Another material | The type in the file differs from the spool's. Without a spool, the type RatOS stored at loading is used. Remapped toolheads are swapped. In COPY and MIRROR both are compared with the first type |
| Not enough filament | The spool has less than the *whole* print needs, as in Fluidd's own dialog. A file does not reliably say how much each toolhead uses, so this can be a false alarm. In COPY and MIRROR each toolhead needs the full amount, and one spool set for both needs it twice |
| No spool | Always, also when the print does not use that toolhead |
| Spool not known to Spoolman | Its number is not in the list of spools that Spoolman gives |
| Amount unknown | The file does not say how much filament it needs |

Fluidd's two settings for warnings switch off the first two. The last one goes when both are off.

## 4. Has someone solved it?

| Project | What it does | COPY and MIRROR |
|---|---|---|
| [Moonraker issue 1057](https://github.com/Arksine/moonraker/issues/1057), [pull request 1059](https://github.com/Arksine/moonraker/pull/1059) | A spool per tool inside Moonraker, chosen by the active extruder. Open since March 2026, has conflicts. The maintainer's objections: existing workflows would break, and no dependence on objects outside official Klipper. He was also undecided about AI-generated code then; there is a policy now, see [Offering it upstream](#offering-it-upstream) | Not handled |
| [Fluidd](https://docs.fluidd.xyz/features/multi-material/), [Mainsail](https://docs.mainsail.xyz/features/spool-management/) | Spool per tool in macro variables; the user's tool macro must call `SET_ACTIVE_SPOOL` | Not handled |
| [Happy Hare](https://github.com/moggieuk/Happy-Hare/wiki/Spoolman-Support), [AFC](https://github.com/AFCProject/AFC-Klipper-Add-On), [Lineux Toolchanger](https://github.com/3dfiyMyLife/Lineux-Toolchanger) | Klipper add-ons and macros that switch the active spool on a tool change | Not applicable, one extruder feeds |
| RatOS | No issue or code about it was found | |

Nobody was found who counts two spools in COPY or MIRROR. Switching the active spool on a tool change is common, always by a macro or a Klipper add-on.

Related bugs in Moonraker's counting:

- [Issue 1125](https://github.com/Arksine/moonraker/issues/1125): after a restart of Moonraker alone, the first change of spool could charge the whole E position since Klipper started. Neither the pinned nor the current version has it; versions in between do.
- The pinned version does not start again from the current position when the spool changes on the same extruder ([pull request 1046](https://github.com/Arksine/moonraker/pull/1046)). After unloading, the first stretch of the new spool is not counted, as much as was pulled back.

## 5. The hook for tool changes

RatOS calls an empty macro, `_USER_AFTER_TOOLCHANGE`, after a change of toolhead. The user redefines it in `printer.cfg`, together with everything else Spoolman needs. The whole block is in [USAGE.md](../USAGE.md#-spoolman-with-two-toolheads); `tests/test_tool_change_hook.py` takes it from there and runs it.

The `{% else %}` in the hook matters: with `ID=None` the documented `SET_ACTIVE_SPOOL` would select spool 0.

`_USER_START_PRINT` is needed because of Klipper's start. RatOS selects the default toolhead half a second after it, but Moonraker offers `spoolman_set_active_spool` only once it has seen that Klipper is ready, so that first call can get lost. If the print then uses only the toolhead that is already active, `START_PRINT` activates no extruder **[run]**, and the spool from before the restart would be charged.

Where RatOS could call it from:

| | A. In `T0` and `T1` | B. At the end of `_SELECT_TOOL` and the `_IDEX_*` macros | C. In a wrapper around `ACTIVATE_EXTRUDER` |
|---|---|---|---|
| Tool changes in the print file | yes | yes | yes |
| Start of a print, resume, homing | no | yes | yes |
| Purging inside a tool change (`_TOOLHEAD_WAKEUP`: 50 mm at the first change, 25 mm at each one with standby) | charged to the old spool, unless the call comes first | charged to the old spool | right |
| Loading the other toolhead, joined spools | no | no | yes |
| `REMAP_TOOLHEADS` | wrong toolhead | right | right |
| Change to RatOS | the generator in TypeScript | four macros that are edited often | one new macro of 5 lines in `macros/idex/overrides.cfg`, where RatOS wraps `SET_PRESSURE_ADVANCE` the same way |

**Chosen: C** (owner, 2026-12-29). `T0` and `T1` still cause the switch, since they end in `ACTIVATE_EXTRUDER`. With an empty hook RatOS's macros do the same as before: the comparison with the old stack shows no difference in 81 runs **[run]**. The hook must not feed filament or move the toolhead. It also runs when the toolhead is already active, which does no harm.

A hook called from Python, through Klipper's `extruder:activate_extruder` event, would catch the same changes for more code, so it was dropped.

## 6. Options for COPY and MIRROR

The hook makes two-colour prints right. In COPY and MIRROR it selects T0's spool, and T1's is still not charged.

| | 1. A small Moonraker component of our own | 2. A changed `spoolman.py` | 3. Macros only |
|---|---|---|---|
| How | Next to Moonraker's component. While another extruder follows the active one, it adds the same length to that toolhead's spool, through the queue the existing component already has. It never touches the active spool | A spool per extruder inside Moonraker's component, as in pull request 1059, plus COPY and MIRROR | Macros remember E at the start of COPY and send the difference to Spoolman at the end, with `curl` through RatOS's shell command |
| Result | right | right | rough: retractions, pauses, a spool change and a cancelled print all need their own code |
| Spoolman offline | waits, as today | waits | lost |
| Cost | 85 lines and tests, one line in RatOS's script that links extensions, one section in `moonraker.conf` | About 200 changed lines, and our own fork of Moonraker | About 80 lines of macros, hard to test |
| When Moonraker updates | The file stays. It uses two or three internals of `spoolman.py`, which may change | The updater calls the checkout dirty and its recovery removes the change. So it takes a fork that we merge again and again | Not affected |
| When RatOS updates | RatOS links the file again itself | Its `moonraker.conf` pins the original version, so that needs a patch too | Macros may conflict |

A component of our own is not a new idea for RatOS: it installs the timelapse component the same way. `ratos-common.sh:278-280` lists it, and the linking code adds the file to `.git/info/exclude` (`src/server/helpers/extensions.ts:36-59`), so Moonraker's updater does not see a changed checkout and a cleanup leaves the link alone. Only a new clone of Moonraker loses the link, until RatOS links its extensions again.

The pin helps too: RatOS holds Moonraker at one commit, so the internals change only when RatOS moves it.

**Chosen: 1** (owner, 2026-12-29).

### How the component works

It reads `toolhead.extruder`, `toolhead.position`, `motion_queue` of every extruder and `spool_id` of every `T<n>` macro. `extruder` belongs to T0, `extruder1` to T1.

1. When E of the active extruder grows past its highest position, Moonraker's component charges the active spool. While `extruder1.motion_queue` is the active extruder, ours charges the same length to the other toolhead's spool. RatOS sets `motion_queue` itself when it turns COPY or MIRROR on or off, so no command or hook is needed, and a restarted Moonraker reads the state again.
2. "The other spool" is the one of the two that is not active now. Fluidd may make T1's spool the active one in COPY; then ours charges T0's. If the same spool is set for both, it is charged twice.
3. What was fed between two readings counts by the state at the first one. RatOS links the motors for a moment in a tool change too, and what was printed just before that belongs to one spool.
4. In single mode, without a `[spoolman]` section, or without a `spool_id` variable, it does nothing.

The retraction and return in a tool change (`toolheads.cfg:594-630, 659-695`), for which RatOS links the motors, cancel out, so with the highest-position rule they charge nothing.

The print history of Moonraker lists only the active spool, so a COPY print shows T0's spool there. The use in Spoolman is right for both.

### Special cases, with the hook and option 1

| Case | What happens |
|---|---|
| Pause and resume | `RESUME` activates the extruder again, so the hook runs. `motion_queue` shows when COPY is back |
| Spool change in the middle of a print | The new spool is chosen for the tool in Fluidd, which also makes it active if the tool is. Purging before the choice goes to the old spool. Moonraker's pinned version misses a stretch as long as the unloading |
| New spool for T1 in COPY or MIRROR | Fluidd makes it the active spool, because RatOS marks both tools as active. Our component then charges T0's instead, so both are still right |
| Cancelled print | What was fed until then is charged, for both spools |
| Moonraker restarts during a print | The active spool is in its database, T1's in Klipper's variable, so counting goes on. What was fed while it was down is lost for both spools, plus up to 5 seconds not yet sent. Moonraker does the same with one toolhead |
| Klipper restarts | `spool_id` becomes `None`, so the restore block is needed. It runs at 0.1 s, before RatOS selects the default toolhead at 0.5 s (`toolheads.cfg:748-756`), so the hook then sets the right spool. If Moonraker is not ready for that call yet, the start of the next print does it |
| Emergency stop | Moves already planned are charged, a few millimetres |
| No spool chosen for a toolhead | Its filament is not counted. Our Fluidd warns before the print, nothing else does. In COPY and MIRROR the other one is still charged |
| Active spool chosen by hand, not for a toolhead | It counts until the start of the next print or the next activation of an extruder. Then the toolhead's own spool is set again, or none if it has none |
| Last moments before a tool change | Moonraker drops what was fed since its last reading, at most a quarter of a second. That is about half a millimetre per change on average, or 0.1 g in a print with 80 changes |

## 7. Tests

All run in `tests/run_all.sh`.

| Test | What runs | What it shows |
|---|---|---|
| `test_tool_change_hook.py` | RatOS's real macros in Klipper's batch mode, with the block from USAGE.md | The hook is called with the right toolhead for `T0` and `T1`, COPY, MIRROR, loading and unloading the other toolhead, remapped toolheads, and before the purge of a tool change. The right spool is set, also after a restart, at the start of a print, and without a spool |
| `test_spoolman_idex.py` | The Moonraker that RatOS pins, with its own Spoolman component and ours. Klipper and Spoolman are small stand-ins | COPY charges both spools, single mode one. Retractions, the change of mode, a new spool in the middle, T1's spool as the active one, the same spool twice, no spool, a start of Moonraker during a COPY print, no `[spoolman]` section |
| `test_moonraker_extensions.py` | RatOS's own check of its extensions, with a stand-in for the `ratos` command | The component is registered, once, next to timelapse |
| `differential.py` | All macros against the old stack | Nothing else changed |

`scripts/setup-moonraker.sh` installs that Moonraker in `build/moonraker` and `.venv-moonraker`; `rebuild.sh` calls it.

Not tested: a newer Moonraker than the pinned one, the link that RatOS makes from the registration (timelapse uses the same code), a real Spoolman server, and the printer.

**On the printer**, by the owner: a short COPY print, a two-colour print, and a print with T0 only after T1 was used last and Klipper was restarted. Compare Spoolman with the slicer each time.

### With the owner's print farm manager

The owner's farm manager is a separate project that follows the active spool and the `spool_id` of each toolhead. Its own session checked it on 2026-12-30 with a simulated Moonraker and Spoolman and an imitated hook. Our macros and our component did not run there.

- **No filament is charged twice.** The farm never adds the use of the second toolhead itself.
- **About 80 changes of the active spool in a print** cause no messages. They are recorded as spool changes only if the print was started at the printer from a file the farm does not know.
- **No active spool for a while**, because a toolhead has none, changes nothing.
- **A spool set for a toolhead in the farm** also goes into the macro and the saved variable, in the same form as from our Fluidd dialog.
- **A spool changed in the dialog before a print** is not taken for a spool change during a print, and causes no messages. The exception is a print that the farm itself has already started to heat for. This was read in the farm's code, not tried.
- **Not checked:** the order of the events on the real printer, and a restart of Klipper during a print.

Before the owner switches it on: compare the `spool_id` of both toolheads with the spools that are really loaded, and weigh the spools that were used in COPY or two-colour prints.

## 8. Decisions

| Question | Decision |
|---|---|
| Who switches the active spool on a tool change | A macro, with `SET_ACTIVE_SPOOL` as in Moonraker's documentation. No component of ours touches the active spool (owner, 2026-12-29) |
| Where RatOS calls the user's hook | In a wrapper around `ACTIVATE_EXTRUDER` in `macros/idex/overrides.cfg` (owner, 2026-12-29) |
| How the second spool is charged in COPY and MIRROR | By a Moonraker component of our own that reads `extruder1.motion_queue`. No command and no second hook in RatOS (owner, 2026-12-29) |
| A toolhead without a spool | Nothing is counted for it, as Moonraker does with one toolhead (owner, 2026-12-29). Fluidd's dialog before a print always warns about it (owner, 2026-12-30) |
| The dialog before a print | Both toolheads in one dialog, only on IDEX. Warnings in the row and no separate windows. The amount is compared with the whole print, as Fluidd does (owner, 2026-12-30) |
| Where the macros live | In the user's `printer.cfg`, copied from USAGE.md. Our fork has only the empty hook, the wrapper that calls it, and the component (owner, 2026-12-29) |
| What is offered to RatOS | The hook, and a change to RatOS's documentation that shows Spoolman with two toolheads (owner, 2026-12-29). The component stays with us |

The answer about a missing spool is also used as a rule: where the owner did not decide otherwise, two toolheads behave as one does today. From it follow, without a question of their own: filament fed while Moonraker restarts is not recovered, and an active spool chosen by hand is not corrected before the next print or tool change.

The component follows the same split: RatOS links its file, which does nothing by itself, and the user switches it on with an empty section, `[spoolman_idex]`, next to `[spoolman]` in `moonraker.conf`.

Whether to offer anything to Moonraker is open; the recommendation is below.

### Offering it upstream

**RatOS.** Two pull requests, after RatOS has moved to Kalico (owner, 2026-12-29) and the hook has run on the owner's printer ([WORKFLOW.md](WORKFLOW.md), rule 11). Patch 0017 is only the hook, 13 lines in two files, and applies to `v2.1.x-development` (9a820c03) without our other patches. After the move it has to be checked again. The hook goes to `Rat-OS/RatOS-configurator`, as a commit of its own without port changes. The documentation goes to the website's source in [`Rat-OS/RatOS`](https://github.com/Rat-OS/RatOS), folder `site`. Three pages under `site/docs/configuration` need it: `macros.md` (a section for the hook under "User macro hooks"), `macros_list.md` (its name under `macros/user-hooks.cfg`) and `idex.md` (Spoolman with two toolheads, with the block from USAGE.md). Without our component it has to say that COPY and MIRROR count one spool only.

**Moonraker.** Recommendation: do not offer the component as a patch.

- It reads `spool_id` from g-code macros. The maintainer has declined to rely on macros twice, because they are not a stable interface ([948](https://github.com/Arksine/moonraker/pull/948), [1054](https://github.com/Arksine/moonraker/pull/1054)). He suggested a component of one's own for such cases.
- It works around the single active spool. What fits Moonraker is a spool per extruder inside `spoolman.py`, which pull request 1059 already attempts.
- [Moonraker's AI policy](https://github.com/Arksine/moonraker/blob/master/AI_POLICY.md) accepts AI-generated code only from approved contributors, and asks for pull request texts and bug reports written by a person.

What could help there is a short comment on issue 1057, written by the owner: a spool per extruder is not enough for COPY and MIRROR, and `motion_queue`, which is part of official Klipper, shows which extruders feed together. If Moonraker gets this one day, our component can go.

### Still to do

1. The test on the printer, see section 7.
2. The texts for RatOS.

## 9. Noticed on the way

- RatOS loses a registered extension whose file has moved (`ratos-common.sh:340-357`). For a Moonraker extension it takes the new path from the list for Klipper, which is empty (`:348`). Then it tests whether the *old* file exists and, if not, removes the new registration again. The next update registers it. Our component's path never changes, so nothing was changed there.
- `ACTIVATE_EXTRUDER EXTRUDER='extruder'` in `idex.cfg:195, 274` has quotes, the other calls do not. A macro that reads the raw parameters gets both forms.
