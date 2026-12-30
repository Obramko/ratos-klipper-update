# Vanilla Fluidd compared with the RatOS fork

Written 2026-12-27. The question: what does vanilla Fluidd lack on a RatOS 2.1.x IDEX printer that is about to move to Klipper v0.14.0?

Everything here comes from reading code. No interface was run and the printer was not contacted. See [What was not seen running](#what-was-not-seen-running).

## Short answer

Vanilla is enough to print with two toolheads. Tool changes, copy and mirror mode, parking, spool joining and toolhead remapping are RatOS macros, and the slicer or the console calls them the same way under any interface.

What you lose is mostly convenience: the IDEX mode buttons that show the current mode, the load and unload dialog that asks for a toolhead, the filament check before a print, the separate extruder card and the sidebar links to the RatOS pages. A few short macros and bookmarks cover the most used of these.

Two fork panels are no loss. Toolhead remapping and spool joining write variables that RatOS 2.1.x never reads.

Before switching, one known obstacle has to go: with vanilla Fluidd open, Klipper can crash during startup. This is a RatOS bug with a known cause. The fix is ready on a local branch, see [STATUS.md](STATUS.md), bug 1.

## What was compared

| | Fork | Vanilla |
|---|---|---|
| Repository | [Rat-OS/fluidd](https://github.com/Rat-OS/fluidd), branch `ratos-experimental` | [fluidd-core/fluidd](https://github.com/fluidd-core/fluidd) |
| Version | [v1.31.0-37](https://github.com/Rat-OS/fluidd/tree/v1.31.0-37), `0c0ff891`, 2024-09-18 | [v1.39.0](https://github.com/fluidd-core/fluidd/tree/v1.39.0), `933b980e`, 2026-12-19 |

RatOS macros were read at [`9a820c03`](https://github.com/Rat-OS/RatOS-configurator/tree/9a820c035a4f112a5c78087ab343b5523be62831) (v2.1.3).

### Base commit

The fork is based on vanilla [`8e2c501f`](https://github.com/fluidd-core/fluidd/commit/8e2c501f844d1d185dcb468ba3960c576da2addc) of 2024-09-17, a few days after v1.30.4. The fork's own version number, v1.31.0-37, does not mean that it contains vanilla v1.31.0.

- `8e2c501f` is the git merge base, and of all candidates it has the fewest files that differ from the fork's head.
- The history looks different at first. The merge of upstream (`64ce9e72`) was reverted at once (`da65cc67`). But the author had copied the same changes by hand just before it, so the code is at the level of `8e2c501f`. Only three translations (fr, pt_BR, tr) and the dependency versions stayed at the level of 2024-08-27.
- The fork's own work is 103 files, +7647 and −1952 lines, not counting translations, changelog and lockfile.

Left out as not being features: version bumps, translations, generated `components.d.ts`, package URLs and the disabled deploy job.

## Feature table

"Vanilla" means v1.39.0. Importance is for printing with two toolheads on this printer.

| Feature of the fork | Vanilla | Depends on in RatOS | Without the fork | Importance |
|---|---|---|---|---|
| **IDEX mode buttons**: Single, Copy, Mirror, Park, with the current mode highlighted ([code][f-idex]) | No. Only Park, in the Tool card menu, since v1.35.0 ([`066ca881`][066ca881]) | Macros `IDEX_SINGLE`, `IDEX_COPY`, `IDEX_MIRROR`, `IDEX_PARK` ([idex.cfg][r-idex]); status `dual_carriage.carriage_1` | The same macros appear as buttons in the Macros card. The mode is not shown | Medium |
| **Load/unload dialog**: choose a toolhead and a filament profile ([code][f-select]) | Partly. Load and Unload are in the Tool card menu but send no parameters, so RatOS answers "Please select toolhead!" | `LOAD_FILAMENT`, `UNLOAD_FILAMENT` with `TOOLHEAD`, `TEMP`, `_NAME`, `_TYPE` ([load_filament.cfg][r-load]) | The macro's own button has a form with `TOOLHEAD` and `TEMP`, or use the macros [below](#macros-that-replace-the-buttons) | Medium |
| **Filament profiles and mismatch warning** before a print ([code][f-print]) | No profiles. With Spoolman it checks filament type and remaining length, for one spool only | `T0`/`T1` variables `filament_name`, `filament_type`, restored at startup from saved variables | Spoolman with one spool per toolhead, see [below](#spoolman-with-two-toolheads) | Medium. The fork's check is unreliable with two filaments |
| **Separate Extruder card**: heat, extrude and set pressure advance for either head without a tool change ([code][f-extr]) | Partly. An extruder dropdown in the Tool card sends `ACTIVATE_EXTRUDER` and does not switch back | Klipper only | Select the head with T0 or T1 first, then extrude | Medium |
| **Both-hotends check** before extruding in copy or mirror mode ([code][f-toolhead]) | No | `dual_carriage` status | Check both temperatures yourself. See the warning below the table | Medium |
| **Sidebar links** to Configurator, Realtime Analysis and VAOC, from `navi.json` | No | [fluidd-theme](https://github.com/Rat-OS/fluidd-theme), pages under `/configure` | Bookmarks to `/configure`, `/configure/calibration`, `/configure/analysis` | Medium |
| **Hide macros or categories** while printing, paused or idle; category colour | Partly. A macro can be disabled while printing and has its own colour; categories can be ordered since v1.31.1 ([`0cc0e710`][0cc0e710]) | None | Sort into categories, disable the risky ones while printing | Low |
| **Bed mesh on the dashboard**: load, save, clear and remove a profile | On the Tune page only | None | Tune page, or `BED_MESH_PROFILE LOAD=name` | Low |
| **Leveling button** in the cross and bars controls of the Tool card | Only in the circle controls. `Z_TILT_ADJUST` is in the Tool card menu for all three | None | Tool card menu | Low |
| **Z offset Clear button** | No | None | `SET_GCODE_OFFSET Z=0 MOVE=1` as a macro | Low |
| **Clickable bed map in the Exclude Object dialog** | The dialog is a list. The map is in the G-code preview card, which existed before the fork | None | Preview card | Low |
| **Temperature presets**: order, small buttons, hide from the list | Presets without these | None | Recreate them in the wanted order | Low |
| **Dashboard with up to 6 columns**, minimum column width | Up to 4 | None | None | Low |
| **Console height** 100–800 px | Fixed 300 px on the dashboard | None | Console page, or `custom.css` | Low |
| **Limits sliders** above the configured maximum | Yes: type a larger value into the field | None | Not needed | None |
| **Small print status buttons, grouped outputs, slider and number fields, logo, first-run settings** | No | `default.json` and `appbar-logo.svg` of the theme | `custom.css` for looks, backup and restore for settings | Low |
| **Toolhead remapping panel** ([code][f-remap]) | No | Writes `T0`/`T1` variable `remap`. **RatOS never reads it** | `REMAP_TOOLHEADS TOOLHEADS=0,1` | None |
| **Spool joining panel** ([code][f-join]) | No | Writes `T0`/`T1` variable `join`. **RatOS never reads it** | `JOIN_SPOOLS SPOOLS=0,1` | None |
| **Per-tool alerts**, red T button on runout | No | Variables `alert` and `runout_sensor`. RatOS declares them and never sets them | Runout Sensors card | None |

In both: T0 and T1 buttons with the active head highlighted and its colour dot, macro buttons with a parameter form, a target temperature for each hotend, the Spoolman card with a spool per tool.

> **Copy and mirror mode in vanilla.** Klipper checks the minimum temperature only for the active extruder ([extruder.py](https://github.com/Klipper3d/klipper/blob/v0.14.0/klippy/kinematics/extruder.py), `check_move`). In copy and mirror mode the second extruder follows the first one, so vanilla lets you extrude by hand while the second hotend is cold. Heat both before you press Extrude. A print is not affected, because RatOS heats both itself.

### The two panels that do nothing

Remapping: the fork sends `SET_GCODE_VARIABLE MACRO=T0 VARIABLE=remap ...`. RatOS looks at `_IDEX_REMAP_TOOLHEADS.enabled` instead ([macros.cfg:396][r-macros-396], [toolheads.cfg:43][r-tool-43]), which only the `REMAP_TOOLHEADS` macro sets. RatOS also generates `variable_remap: 0` for both heads, so the panel can show a remapping of T1 to T0 that does not exist.

Joining: the fork writes `join`, while RatOS reads `_IDEX_JOIN_SPOOLS.enabled` ([macros.cfg:574][r-macros-574]), set by `JOIN_SPOOLS`. It needs a filament sensor on both heads.

So with the fork, too, use the macros. RatOS switches both functions off after a print.

### The mismatch check

In the fork it compares names with a plain split at `;`:

- With RatOS's pinned Moonraker a two-filament name arrives as `A";"B`. The quotes are not removed, so the names do not match even when they are right.
- Newer Moonraker versions send a list for several filaments, which the fork cannot read at all.
- A filament loaded without a profile is stored as `unknown` and never matches.

## Is anything in RatOS reachable only through the fork?

No. Every IDEX function is a macro, and the configurator, VAOC and Realtime Analysis are separate web pages. No use of the `printer.ratos` status object was found in the fork's changes.

| Function | Command |
|---|---|
| Single, copy, mirror mode | `IDEX_SINGLE`, `IDEX_COPY`, `IDEX_MIRROR` (home first) |
| Park both heads | `PARK_TOOLHEAD` |
| Swap the heads for the next print | `REMAP_TOOLHEADS TOOLHEADS=0,1`, off with `REMAP_TOOLHEADS TOOLHEADS=` |
| Continue with the other spool on runout | `JOIN_SPOOLS SPOOLS=0,1`, off with `JOIN_SPOOLS SPOOLS=` |
| Load, unload | `LOAD_FILAMENT TOOLHEAD=0 TEMP=220`, `UNLOAD_FILAMENT TOOLHEAD=1 TEMP=220` |

## Workarounds for vanilla

### Macros that replace the buttons

For the user part of `printer.cfg`. They only call RatOS macros. Not tried on the printer.

```ini
[gcode_macro LOAD_T0]
description: Load filament into the left toolhead
gcode:
  {% set temp = params.TEMP|default(220)|int %}
  LOAD_FILAMENT TOOLHEAD=0 TEMP={temp}

[gcode_macro LOAD_T1]
description: Load filament into the right toolhead
gcode:
  {% set temp = params.TEMP|default(220)|int %}
  LOAD_FILAMENT TOOLHEAD=1 TEMP={temp}

[gcode_macro UNLOAD_T0]
description: Unload filament from the left toolhead
gcode:
  {% set temp = params.TEMP|default(220)|int %}
  UNLOAD_FILAMENT TOOLHEAD=0 TEMP={temp}

[gcode_macro UNLOAD_T1]
description: Unload filament from the right toolhead
gcode:
  {% set temp = params.TEMP|default(220)|int %}
  UNLOAD_FILAMENT TOOLHEAD=1 TEMP={temp}

[gcode_macro SWAP_TOOLHEADS_ON]
description: Swap T0 and T1 for the next print
gcode:
  REMAP_TOOLHEADS TOOLHEADS=0,1

[gcode_macro SWAP_TOOLHEADS_OFF]
description: Cancel the toolhead swap
gcode:
  REMAP_TOOLHEADS TOOLHEADS=

[gcode_macro JOIN_SPOOLS_ON]
description: Continue with the other toolhead when a spool runs out
gcode:
  JOIN_SPOOLS SPOOLS=0,1

[gcode_macro JOIN_SPOOLS_OFF]
description: Cancel spool joining
gcode:
  JOIN_SPOOLS SPOOLS=

[gcode_macro IDEX_STATUS]
description: Show the current IDEX mode
gcode:
  {% set mode = printer.dual_carriage.carriage_1|lower %}
  {% if mode in ("copy", "mirror") %}
    RESPOND MSG="IDEX mode: {mode}"
  {% else %}
    RESPOND MSG="IDEX mode: single, T{1 if mode == 'primary' else 0} active"
  {% endif %}
```

In Fluidd's settings, put these together with `IDEX_SINGLE`, `IDEX_COPY`, `IDEX_MIRROR` and `PARK_TOOLHEAD` into one macro category, and set "disabled while printing" for all but `IDEX_STATUS`.

While a print in single mode is paused, RatOS picks the toolhead itself, so the plain Load and Unload in vanilla's Tool menu work then.

### Spoolman with two toolheads

Vanilla can assign a spool to T0 and T1 and remember it over a restart. It needs `variable_spool_id: None` in both tool macros and a small macro that restores the values, both in [Fluidd's documentation](https://github.com/fluidd-core/fluidd/blob/v1.39.0/docs/docs/features/multi-material.md). `printer.cfg` already contains such a block, commented out.

Limits: the check before a print looks at one selected spool, not at one per head. For Spoolman to count the used filament on the right spool, the tool change must also call `SET_ACTIVE_SPOOL`, and RatOS has no user hook for tool changes.

## Could it be done without a fork?

Sizes are rough estimates, for code without tests and translations.

| Missing item | Way | Size |
|---|---|---|
| Load, unload, swap, join, mode query | Macros above | Done, about 50 lines |
| Load and Unload in the Tool menu ask for parameters | Upstream PR: open the existing parameter form there. Useful for every multi-tool printer | Small, 50–100 lines |
| Custom sidebar links | Upstream PR: read `navi.json` from `.fluidd-theme`. Mainsail already has custom links through a file of that name | Small, 100–150 lines |
| Z offset Clear, console height, preset order | One small upstream PR each | Small, 30–100 lines each |
| IDEX mode control | Upstream PR based on the status `dual_carriage`. RatOS macro names are not standard, so it has to accept other names or be configurable | Medium, 200–300 lines |
| Extrude with an inactive head, both-hotends check | Upstream PR in the Tool card. The check alone is small | 30 lines for the check, 300 or more for the rest |
| Filament check per tool | Upstream PR in the Spoolman dialog | Large, 300–500 lines |
| Filament profiles as in the fork | Not worth moving. Spoolman covers most of it | — |

CSS can change only looks. It cannot add buttons or links.

## What the fork lacks

The fork is 27 months behind and has had no release since 2024-09-18.

### Problems with Klipper v0.14.0

- **Saving a spool per tool fails.** The fork sends `SAVE_VARIABLE VARIABLE=T0__SPOOL_ID` ([code][f-spool]). Klipper has required lower case [since January 2025](https://github.com/Klipper3d/klipper/blob/v0.14.0/docs/Config_Changes.md) and answers with an error. Vanilla fixed it in v1.32.0 ([`7b278d6b`][7b278d6b]). This matters only if the `spool_id` block in `printer.cfg` is switched on.
- **The Z offset display depends on a deprecated detail.** The fork shows 0 unless Klipper sends four values for the offset ([code][f-z]). Klipper v0.14.0 still sends four but announces three for the future. Vanilla has not depended on it since v1.35.0 ([`8a3f9616`][8a3f9616]).
- **No problem found elsewhere.** `dual_carriage` still reports `carriage_0` and `carriage_1`, so the fork's mode display should keep working. No other command that the fork sends was found to be removed, but this was a check of the command list and not a test.

### Moonraker

- Vanilla v1.39.0 asks for Moonraker v0.8.0-309 or newer. RatOS pins [`71f9e677`](https://github.com/Arksine/moonraker/commit/71f9e677b81afcc6b99dd5002f595025c38edc7b) of 2024-09-05, which is newer. Of the methods that vanilla calls, only `server.analysis.*` is absent there, so print time analysis will not work until RatOS updates Moonraker.
- The fork will have trouble with newer Moonraker: filament names as a list (see above).

### Security

No published vulnerability was looked for or found. The changes below make vanilla safer. On a home network the risk is low, because an attacker first needs a way to put a file or text on the printer.

- File names were inserted as HTML while dragging. Fixed in v1.38.2 ([`fa85a410`][fa85a410]). The fork has the old code.
- Interface texts, including Klipper and Moonraker messages, go through a filter since v1.36.1 ([`6bb64ade`][6bb64ade]). The fork filters console text, but shows warnings and some labels as raw HTML.
- Scripts of the Diagnostics cards run isolated from the page since v1.38.1 ([`1cd347d5`][1cd347d5]). In the fork they can reach the page.
- The fork's libraries are from August 2024.

### Features that vanilla gained

| Feature | Since | Use on this printer |
|---|---|---|
| Beacon support: card and commands | v1.31.0, v1.35.1 | Direct |
| Preview of G-code with several tools | v1.36.0 | Direct |
| Preview coloured by feature, speed or temperature | v1.38.0, v1.38.1 | Direct |
| PID calibration from the temperature card | v1.31.3 | Direct |
| Turn off one heater | v1.31.4 | Direct |
| Probe accuracy results in a dialog | v1.39.0 | Direct |
| Better reconnection after a lost connection | v1.38.0 | Direct |
| Correct encoding of macro parameters and names with special characters | v1.31.1, v1.31.2 | Direct |
| Backup and maintenance of Moonraker's database | v1.35.0 | Direct |
| Warnings that can be configured | v1.34.4 | RatOS configurations cause some |
| Print time analysis | v1.32.3 | Needs a newer Moonraker |
| Firmware updates from the browser | v1.38.0 | Do not use: RatOS flashes its boards itself |
| Happy Hare and AFC filament changers | v1.34.0, v1.36.0 | None |

## Switching

1. Install the fix for the startup crash first (bug 1 in [STATUS.md](STATUS.md)).
2. Back up the settings. Both versions keep them in the same place in Moonraker's database. Vanilla removes the Extruder card from the saved layout, does not show columns 5 and 6, and drops the fork's extra fields of a macro or category when you edit it.
3. Changing `repo:` in `moonraker.conf` is not enough. Moonraker reads `release_info.json` in `~/fluidd` and [falls back to the repository](https://github.com/Arksine/moonraker/blob/71f9e677b81afcc6b99dd5002f595025c38edc7b/moonraker/components/update_manager/zip_deploy.py) that is really installed. The files in `~/fluidd` have to be replaced with vanilla's release as well. Keep a copy of the old folder for the way back.
4. The `.fluidd-theme` folder can stay. Vanilla reads only `custom.css` and a background picture from it and ignores `navi.json`, `default.json` and `appbar-logo.svg`.
5. The configurator pages under `/configure` are served by nginx and do not depend on the interface.
6. Do not run `ratos frontend fluidd-experimental` afterwards. It installs the fork again.

## Bugs in the fork, seen in code

- With small status buttons switched off, the large Cancel button is missing during a print and appears only when it is paused ([code][f-status]).
- Resetting the minimum cruise ratio would set 0.005 instead of 0.5.
- Preheating from a filament profile always heats T0, never T1.
- The cog next to the IDEX buttons never appears, because it needs a macro `IDEX_CONFIG` that RatOS 2.1.x does not have.
- The mismatch check can fail with an error if the G-code has fewer filaments than are loaded.

## What was not seen running

All of the above, in both interfaces. These points deserve a look first:

- How vanilla behaves with this printer's saved settings and layout.
- Whether vanilla v1.39.0 shows warnings with RatOS's Moonraker and configuration.
- The macros on this page.
- The fork on Klipper v0.14.0, including the mode display.
- The mismatch check with a real two-colour file.

[f-idex]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/toolhead/ToolHeadIdexControl.vue
[f-remap]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/toolhead/ToolheadRemapping.vue#L200
[f-join]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/toolhead/SpoolJoining.vue#L196
[f-select]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/filament-profiles/FilamentProfileSelectDialog.vue
[f-print]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/filament-profiles/FilamentProfilePrintDialog.vue#L195
[f-extr]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/extruder/ExtruderMoves.vue#L219
[f-toolhead]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/mixins/toolhead.ts#L55
[f-spool]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/spoolman/SpoolSelectionDialog.vue#L412
[f-z]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/toolhead/ZHeightAdjust.vue#L126
[f-status]: https://github.com/Rat-OS/fluidd/blob/v1.31.0-37/src/components/widgets/status/StatusControls.vue#L73
[r-idex]: https://github.com/Rat-OS/RatOS-configurator/blob/9a820c035a4f112a5c78087ab343b5523be62831/configuration/macros/idex/idex.cfg
[r-load]: https://github.com/Rat-OS/RatOS-configurator/blob/9a820c035a4f112a5c78087ab343b5523be62831/configuration/macros/load_filament.cfg
[r-macros-396]: https://github.com/Rat-OS/RatOS-configurator/blob/9a820c035a4f112a5c78087ab343b5523be62831/configuration/macros.cfg#L396
[r-macros-574]: https://github.com/Rat-OS/RatOS-configurator/blob/9a820c035a4f112a5c78087ab343b5523be62831/configuration/macros.cfg#L574
[r-tool-43]: https://github.com/Rat-OS/RatOS-configurator/blob/9a820c035a4f112a5c78087ab343b5523be62831/configuration/macros/idex/toolheads.cfg#L43
[066ca881]: https://github.com/fluidd-core/fluidd/commit/066ca881
[0cc0e710]: https://github.com/fluidd-core/fluidd/commit/0cc0e710
[7b278d6b]: https://github.com/fluidd-core/fluidd/commit/7b278d6b
[8a3f9616]: https://github.com/fluidd-core/fluidd/commit/8a3f9616
[fa85a410]: https://github.com/fluidd-core/fluidd/commit/fa85a410
[6bb64ade]: https://github.com/fluidd-core/fluidd/commit/6bb64ade
[1cd347d5]: https://github.com/fluidd-core/fluidd/commit/1cd347d5
