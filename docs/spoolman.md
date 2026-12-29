# Spoolman with two toolheads

Researched, decided and written on 2026-12-29. Tested offline, not on a printer, and not published yet. The questions: how to charge the right spool after a tool change, and how to charge both spools in COPY and MIRROR mode, where both extruders feed at once.

## Short answer

- **Today:** RatOS never tells Moonraker about a tool change. Moonraker charges everything to the one spool that is active, whichever toolhead prints. In COPY and MIRROR it counts one of the two extruders, so half of the filament is missing.
- **`T0` and `T1` are g-code macros**, not commands registered in Python. The practical result is still what the owner said: `rename_existing` in `[gcode_macro T0]` stops Klipper from starting. There are ways around it, but `T0`/`T1` are the wrong place for a hook anyway, because RatOS changes the toolhead in many places without them.
- **The active spool is switched by a macro** that calls `SET_ACTIVE_SPOOL`, the way Moonraker's and Fluidd's documentation describe it. RatOS had no place for that call, so our fork has a user hook for it, called whenever an extruder is activated (patch 0017).
- **COPY and MIRROR are not solved by that,** because Moonraker has one active spool. Klipper's status shows which extruder's motion each motor follows, so a small Moonraker component of our own charges the second spool (patch 0018).

## Switching it on

Needs our fork with the patches 0017 and 0018, and a working `[spoolman]` section in `moonraker.conf`.

1. Update RatOS first. This links the component into Moonraker.
2. Copy the block from [section 5](#5-the-hook-for-tool-changes) into `printer.cfg`, below `[include RatOS.cfg]`. Remove older copies of these macros. Restart Klipper.
3. For COPY and MIRROR, add an empty section to `moonraker.conf` and restart Moonraker:

   ```ini
   [spoolman_idex]
   ```

4. Choose a spool for each toolhead in Fluidd's Spoolman card. The choice belongs to the toolhead: at the start of a print and at every tool change it replaces an active spool that was chosen in another way, also in the dialog before a print.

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
- The dialog before a print asks for one spool and sets only the active spool, not the tool's variable.
- After a Klipper restart the variables are `None` again. Fluidd's documentation has a `delayed_gcode` that restores them. In the owner's `printer.cfg` the variables are on and that block is commented out, so the choice is saved but not restored.
- Our Fluidd compares the filament *type* per tool before a print. Nobody checks the remaining length per tool.
- Other clients read the same variable and the same saved values, so a design should keep both.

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

RatOS calls an empty macro, `_USER_AFTER_TOOLCHANGE`, after a change of toolhead. The user redefines it in `printer.cfg`, together with everything else Spoolman needs. The whole block, which `tests/test_tool_change_hook.py` takes from this page and runs:

```ini
# Spoolman with two toolheads. Below [include RatOS.cfg]
[gcode_macro T0]
variable_spool_id: None

[gcode_macro T1]
variable_spool_id: None

# From Moonraker's documentation
[gcode_macro SET_ACTIVE_SPOOL]
gcode:
  {% if params.ID %}
    {% set id = params.ID|int %}
    {action_call_remote_method("spoolman_set_active_spool", spool_id=id)}
  {% else %}
    {action_respond_info("Parameter 'ID' is required")}
  {% endif %}

[gcode_macro CLEAR_ACTIVE_SPOOL]
gcode:
  {action_call_remote_method("spoolman_set_active_spool", spool_id=None)}

# From Fluidd's documentation: remember the spools over a restart
[delayed_gcode RESTORE_SELECTED_SPOOLS]
initial_duration: 0.1
gcode:
  {% set svv = printer.save_variables.variables %}
  {% for object in printer %}
    {% if object.startswith('gcode_macro ') and printer[object].spool_id is defined %}
      {% set macro = object.replace('gcode_macro ', '') %}
      {% set var = (macro + '__SPOOL_ID')|lower %}
      {% if svv[var] is defined %}
        SET_GCODE_VARIABLE MACRO={macro} VARIABLE=spool_id VALUE={svv[var]}
      {% endif %}
    {% endif %}
  {% endfor %}

# RatOS calls this after every change of toolhead
[gcode_macro _USER_AFTER_TOOLCHANGE]
gcode:
  {% set spool = printer["gcode_macro T%s" % params.TOOLHEAD].spool_id %}
  {% if spool %}
    SET_ACTIVE_SPOOL ID={spool}
  {% else %}
    CLEAR_ACTIVE_SPOOL
  {% endif %}

# A print that starts with the toolhead that is already active changes nothing,
# so set its spool here. Add the line to your own _USER_START_PRINT if you have one
[gcode_macro _USER_START_PRINT]
gcode:
  _USER_AFTER_TOOLCHANGE TOOLHEAD={0 if printer.toolhead.extruder == 'extruder' else 1}
```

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
| No spool chosen for a toolhead | Its filament is not counted, without a message, as with one toolhead today. In COPY and MIRROR the other one is still charged |
| Active spool chosen by hand, also in Fluidd's dialog before a print | It counts until the start of the next print or the next activation of an extruder. Then the toolhead's own spool is set again, or none if it has none |
| Last moments before a tool change | Moonraker drops what was fed since its last reading, at most a quarter of a second. That is about half a millimetre per change on average, or 0.1 g in a print with 80 changes |

## 7. Tests

All run in `tests/run_all.sh`.

| Test | What runs | What it shows |
|---|---|---|
| `test_tool_change_hook.py` | RatOS's real macros in Klipper's batch mode, with the block from section 5 | The hook is called with the right toolhead for `T0` and `T1`, COPY, MIRROR, loading and unloading the other toolhead, remapped toolheads, and before the purge of a tool change. The right spool is set, also after a restart, at the start of a print, and without a spool |
| `test_spoolman_idex.py` | The Moonraker that RatOS pins, with its own Spoolman component and ours. Klipper and Spoolman are small stand-ins | COPY charges both spools, single mode one. Retractions, the change of mode, a new spool in the middle, T1's spool as the active one, the same spool twice, no spool, a start of Moonraker during a COPY print, no `[spoolman]` section |
| `test_moonraker_extensions.py` | RatOS's own check of its extensions, with a stand-in for the `ratos` command | The component is registered, once, next to timelapse |
| `differential.py` | All macros against the old stack | Nothing else changed |

`scripts/setup-moonraker.sh` installs that Moonraker in `build/moonraker` and `.venv-moonraker`; `rebuild.sh` calls it.

Not tested: a newer Moonraker than the pinned one, the link that RatOS makes from the registration (timelapse uses the same code), a real Spoolman server, and the printer.

**On the printer**, by the owner: a short COPY print, a two-colour print, and a print with T0 only after T1 was used last and Klipper was restarted. Compare Spoolman with the slicer each time.

## 8. Decisions

| Question | Decision |
|---|---|
| Who switches the active spool on a tool change | A macro, with `SET_ACTIVE_SPOOL` as in Moonraker's documentation. No component of ours touches the active spool (owner, 2026-12-29) |
| Where RatOS calls the user's hook | In a wrapper around `ACTIVATE_EXTRUDER` in `macros/idex/overrides.cfg` (owner, 2026-12-29) |
| How the second spool is charged in COPY and MIRROR | By a Moonraker component of our own that reads `extruder1.motion_queue`. No command and no second hook in RatOS (owner, 2026-12-29) |
| A toolhead without a spool | Nothing is counted for it and nothing is said, as Moonraker does with one toolhead (owner, 2026-12-29) |
| Where the macros live | In the user's `printer.cfg`, copied from this page. Our fork has only the empty hook, the wrapper that calls it, and the component (owner, 2026-12-29) |
| What is offered to RatOS | The hook, and a change to RatOS's documentation that shows Spoolman with two toolheads (owner, 2026-12-29). The component stays with us |

The answer about a missing spool is also used as a rule: where the owner did not decide otherwise, two toolheads behave as one does today. From it follow, without a question of their own: filament fed while Moonraker restarts is not recovered, and an active spool chosen by hand is not corrected before the next print or tool change.

The component follows the same split: RatOS links its file, which does nothing by itself, and the user switches it on with an empty section, `[spoolman_idex]`, next to `[spoolman]` in `moonraker.conf`. Not part of this work: a check of the remaining length per toolhead in Fluidd.

Whether to offer anything to Moonraker is open; the recommendation is below.

### Offering it upstream

**RatOS.** Two pull requests, after RatOS has moved to Kalico (owner, 2026-12-29) and the hook has run on the owner's printer ([WORKFLOW.md](WORKFLOW.md), rule 11). Patch 0017 is only the hook, 13 lines in two files, and applies to `v2.1.x-development` (9a820c03) without our other patches. After the move it has to be checked again. The hook goes to `Rat-OS/RatOS-configurator`, as a commit of its own without port changes. The documentation goes to the website's source in [`Rat-OS/RatOS`](https://github.com/Rat-OS/RatOS), folder `site`. Three pages under `site/docs/configuration` need it: `macros.md` (a section for the hook under "User macro hooks"), `macros_list.md` (its name under `macros/user-hooks.cfg`) and `idex.md` (Spoolman with two toolheads, with the block from section 5). Without our component it has to say that COPY and MIRROR count one spool only.

**Moonraker.** Recommendation: do not offer the component as a patch.

- It reads `spool_id` from g-code macros. The maintainer has declined to rely on macros twice, because they are not a stable interface ([948](https://github.com/Arksine/moonraker/pull/948), [1054](https://github.com/Arksine/moonraker/pull/1054)). He suggested a component of one's own for such cases.
- It works around the single active spool. What fits Moonraker is a spool per extruder inside `spoolman.py`, which pull request 1059 already attempts.
- [Moonraker's AI policy](https://github.com/Arksine/moonraker/blob/master/AI_POLICY.md) accepts AI-generated code only from approved contributors, and asks for pull request texts and bug reports written by a person.

What could help there is a short comment on issue 1057, written by the owner: a spool per extruder is not enough for COPY and MIRROR, and `motion_queue`, which is part of official Klipper, shows which extruders feed together. If Moonraker gets this one day, our component can go.

### Still to do

1. Build and publish the fork with patches 0017 and 0018.
2. The test on the printer, see section 7.
3. The texts for RatOS.

## 9. Noticed on the way

- RatOS loses a registered extension whose file has moved (`ratos-common.sh:340-357`). For a Moonraker extension it takes the new path from the list for Klipper, which is empty (`:348`). Then it tests whether the *old* file exists and, if not, removes the new registration again. The next update registers it. Our component's path never changes, so nothing was changed there.
- `ACTIVATE_EXTRUDER EXTRUDER='extruder'` in `idex.cfg:195, 274` has quotes, the other calls do not. A macro that reads the raw parameters gets both forms.
