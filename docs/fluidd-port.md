# Fluidd 1.39.0 with the RatOS features

The useful changes of RatOS's Fluidd fork, applied again on top of vanilla Fluidd v1.39.0. Why this is worth doing is in [fluidd-fork.md](fluidd-fork.md). Published: `v1.39.0-ratos.1` on 2026-12-28, on the owner's printer since 2026-12-29, and `v1.39.0-ratos.2` on 2026-12-30, not on a printer yet.

| | |
|---|---|
| Base | fluidd-core/fluidd, tag `v1.39.0`, commit `933b980e` |
| Taken from | Rat-OS/fluidd, `ratos-experimental`, commit `0c0ff891` |
| Branch | `ratos/v1.39.0`, 31 commits: 18 features and settings, 10 bug fixes, 1 with tests only, 2 for releases |
| Meant for | `Obramko/fluidd`, first version `v1.39.0-ratos.1` |
| Size | 30 new files and 42 changed ones, 2,597 lines added and 106 removed, tests included |

Both projects are under the GPL-3.0, so the code may be reused. Commits that use code or design of the RatOS fork name its author, HelgeKeck, as co-author.

Each feature is one commit that behaves like the RatOS fork. Every bug fix on top of it is a commit of its own; they are listed under [Bugs](#bugs-of-the-ratos-fork).

## What was carried over

"IDEX only" means that the feature needs `dual_carriage` in Klipper's status and does not appear on other printers.

| Feature | Commit | IDEX only | G-code sent |
|---|---|---|---|
| Buttons for single, copy, mirror and park; the current mode is highlighted | `cbe3c3d0` | Yes | `IDEX_SINGLE`, `IDEX_COPY`, `IDEX_MIRROR`, `IDEX_PARK` |
| Extruding is blocked until every hotend that will move is hot | `cf422ca1` | Any printer with synced extruders | None |
| Load and Unload ask for the toolhead and the temperature | `eff6200d` | Yes | `LOAD_FILAMENT TOOLHEAD=1 TEMP=235` |
| Extruder card: temperature, extrude and retract with either head, pressure advance | `6d87b65b` | Yes | See below |
| Sidebar links from `navi.json` in the theme folder | `d61a4c8e` | No, but needs the file | None |
| Settings of the old fork: columns 5 and 6, order of macro categories | `d23c177a` | No | None |
| Button that sets the Z offset to zero | `606f7473` | No, shown when the offset is not zero | `SET_GCODE_OFFSET Z=0 MOVE=1` (`MOVE=0` when Z is not homed) |
| Leveling button in the cross and bars controls; it is highlighted until the bed is leveled | `c3d6f25d` | No, needs `z_tilt` or `quad_gantry_level` | `Z_TILT_ADJUST` or `QUAD_GANTRY_LEVEL` |
| Height of the console on the dashboard | `9e5d8519` | No | None |
| Temperature presets can be sorted and hidden | `44233128` | No | None |
| Macros and categories can be hidden while printing, paused or not printing; categories have a colour | `9aa9ef6c` | No | None |
| Load, save and remove bed mesh profiles from the dashboard card | `0fd71a86` | No | `BED_MESH_PROFILE LOAD=`, `SAVE=`, `REMOVE=` |
| Map of the bed in the Exclude Object dialog | `661674ce` | No | Vanilla's |
| Filament list, and a check of the filament type before a print | `d5895a68` | Yes | `LOAD_FILAMENT … _NAME="\"…\"" _TYPE="\"…\""` |
| Spools of both toolheads before a print, with warnings | `31ee3150` | Yes, and needs `spool_id` in `T0` and `T1` | `SET_GCODE_VARIABLE MACRO=T1 VARIABLE=spool_id VALUE=…`, `SAVE_VARIABLE VARIABLE=t1__spool_id VALUE=…` |
| Dashboards of the old fork | `6a9c6094` | No | None |
| Logo in the header from `appbar-logo.svg` in the theme folder | `d9aae3d3` | No, but needs the file | None |
| Settings of a new installation from `default.json` in the theme folder | `47b8476f` | No, but needs the file | None |
| Release workflow and the repository name for Moonraker | `6210362c` | – | – |

Details that are easy to miss:

- **Extruding with the inactive head.** The card activates the other extruder, extrudes and switches back in a second script. That second script also runs when the first one fails, so the active extruder does not stay switched.
- **Extruder card switched off.** Its controls return to the Tool card, as in vanilla.
- **Bed mesh profiles on a phone.** The Profiles button is hidden below 600 pixels, where it would make the page wider than the screen. The Tune page has the same functions.
- **Logo.** It stands before the printer name and is 40 pixels high. Below 600 pixels it is hidden, because it would leave room for only two or three letters of the name; vanilla hides its own logo there too. The word "RatOS" in the picture is white, so on the light theme only the green part is visible. The picture was not changed.

### Settings of a new installation

When Moonraker has no settings of Fluidd at all, Fluidd reads `default.json` from the theme folder once and saves it. For RatOS this gives the dark green theme, the name "RatOS", three columns and the macro categories. The file is a settings backup, so it is read by the same code as saved settings of the old fork.

- **When it does not run.** One saved group is enough to stop it. It also does nothing when the settings could not be read, or before the login with `force_logins`. After the login it runs.
- **Webcams** in the file are ignored.
- **Without the file**, or with a broken one, Fluidd starts like vanilla. Its empty settings are then saved, so a file that is added later is not read. It can still be restored by hand in the settings.
- **Switching from the old fork** changes nothing, because its settings are in the database.

### The filament check

On an IDEX printer with a spool for each toolhead, a dialog before the print shows both spools, lets you change them and warns about the type and the amount. When it opens and what it does: [spoolman.md](spoolman.md#the-dialog-before-a-print). All other printers keep vanilla's dialog.

When that dialog does not open, the older check runs. It compares the filament *type* of each tool with the types in the sliced file and asks "Print anyway?" when they differ. The loaded type is the one RatOS stored when the filament was loaded, or else the one of the tool's Spoolman spool.

It is limited:

- Two colours of the same material are not told apart.
- An unknown filament raises no alarm.
- The Moonraker that RatOS pins does not say which tools a file uses. A filament that is listed in the slicer but not used can cause a false alarm.
- It runs for prints started in Fluidd. "Upload and print" and prints started by a slicer are not checked.
- The type list has one entry per slicer filament, so for a copy or mirror print only T0 is compared.

## What was left out

| Feature of the fork | Reason |
|---|---|
| Toolhead remapping and spool joining panels | They write variables that RatOS never reads. The macros in [fluidd-fork.md](fluidd-fork.md) do the job |
| Spool per tool in the Spoolman card | Vanilla's is used. The fork's fails with Klipper v0.14.0 |
| Printer limits as sliders | Vanilla has them |
| Preheating from a filament profile, import of profiles from sliced files | Presets and Spoolman cover this |
| Alerts per tool | They depend on the parts above |
| Small status and temperature buttons, grouped outputs, combined slider and number fields | Only looks, with many changes in vanilla's files |
| Six dashboard columns | Vanilla has four. Cards from columns 5 and 6 move to the fourth |

Bugs in these parts are not fixed. They are listed in the next section.

## Bugs of the RatOS fork

The fork was built from `0c0ff891` and ran against the simulated IDEX printer. "Seen" means seen there, in the running interface. "Test" means a unit test that fails without the fix.

### Fixed in commits of their own

| Bug | Confirmed by | Fix | In vanilla v1.39.0 | Worth reporting |
|---|---|---|---|---|
| In copy and mirror mode, one filament can be loaded or unloaded. For T1 no motor turns and RatOS still reports success. For T0 both motors turn, also when T1 is cold | Seen, and motor steps counted in Klipper | `726b1595` | No such feature | Yes: the cause is in the macros, see below |
| During a pause the user can choose T1, but RatOS loads T0 without a word | Seen | `7b1cdc7b` | No such feature | RatOS fork only |
| Extruding with the inactive head sets the flow from 90 % back to 100 %. Extruding with either head leaves relative extrusion on | Seen, test | `9047f548` | No, it saves and restores the state | RatOS fork only |
| Temperature presets saved by vanilla Fluidd disappear from the menu | Seen | `4dc6efd4` | No such feature | RatOS fork only |
| Macros hidden in standby appear while the printer homes or runs a macro. After a cancelled print too: the fork compares with "canceled", the state is "cancelled" | Seen for homing, test for both | `eb2e3ea7` | No such feature | RatOS fork only |
| The filament check mixes up tools. With only T1 loaded it is compared with the filament of T0. When a file uses one filament and two are loaded, the Print button does nothing | Seen, test | `46b20aa6` | No such feature | RatOS fork only |
| The filament check compares names, so "Generic PLA" and "Generic PLA @V-Core" are a mismatch | Test | `a6e33c6b` | No such feature | No, a matter of design |
| A filament with a quote or a semicolon in its name cannot be loaded: "Malformed command" | Seen, test | `c40dc36d` | No such feature | RatOS fork only |
| During a print, clearing the bed mesh asks "load profile?" with an empty name, and loading a profile asks "clear the bed mesh?" | Seen in the fork and in vanilla | `37ca1f3f` | **Yes**, and in `develop` on 2026-12-28 | **Yes, to fluidd-core/fluidd** |
| When Moonraker answers the first read of the settings with an error, Fluidd saves empty settings over the existing ones | Test. Not seen on a running printer | `f8fea937` | **Yes**; found in vanilla's code, not in the fork's | **Yes, to fluidd-core/fluidd** |

`37ca1f3f` and `f8fea937` touch only vanilla's files and apply to plain v1.39.0.

### Gone without a commit

These were all seen in the fork. They come from how its components were built. The components here are new or vanilla's, so there was nothing to fix, and a commit that first adds the bug would be artificial.

| Bug | Why it is gone | Worth reporting |
|---|---|---|
| **The load dialog goes back from T1 to T0** as soon as the printer reports another temperature. The filament is then loaded into the wrong head | New dialog. It chooses a head only when it opens | RatOS fork only, the most dangerous one |
| **A print starts by itself.** While the mismatch dialog is open, unloading both filaments starts the print | The check is a plain question. Only an answer starts the print | RatOS fork only |
| The mismatch dialog always appears for a file with two filaments, because quotes stay in the names | Vanilla splits the list correctly | RatOS fork only |
| **All settings can be overwritten.** If one of the seven settings groups is missing in Moonraker's database, the fork replaces all of them with `default.json` from the theme | The file is read only when nothing at all is saved. Unit test: with one group missing, the others stay | RatOS fork only |
| History is missing in the sidebar and Home is always highlighted | Vanilla's menu is used, the links are added below it | RatOS fork only |
| Macro categories created in vanilla Fluidd disappear from the dashboard with their macros | A category is hidden only when that was chosen | RatOS fork only |
| The head chosen in the Extruder card is saved on the printer, so it changes in every open browser | The choice belongs to the open page | No |

### Not fixed: these parts were left out

| Bug | Confirmed by |
|---|---|
| With small status buttons switched off, there is no Cancel button during a print | Seen |
| Resetting the minimum cruise ratio sets 0.005 instead of 0.5. Vanilla is correct | Seen |
| Preheating from a filament profile always heats T0 | Seen |
| The cog next to the mode buttons never appears. It needs a macro `IDEX_CONFIG`, which RatOS does not have | Code only |
| Saving a spool per tool fails with Klipper v0.14.0. Vanilla is correct | Code only |
| The remapping and joining panels write variables that RatOS never reads | Code only |

### Seen, but not explained

The links to the configurator were missing on one page load of the fork, after 6 seconds, and on one of this build, after 4 seconds. They appeared in all of about 85 later loads of the two, at the latest after 4.5 seconds. No cause was found, so there is no fix.

### Where to report

- **fluidd-core/fluidd** accepts issues and pull requests. The bed mesh questions and the failed read of the settings belong there. Both fixes are small, so a pull request for each would do.
- **Rat-OS/fluidd** has issues switched off and its last push was in September 2024. Only a pull request against `ratos-experimental` would be possible. The fixes here do not apply to that old code and would have to be written again. The bugs in bold in the second table would be worth it if RatOS still maintains the fork.
- **Rat-OS/RatOS-configurator** accepts issues. `LOAD_FILAMENT` and `UNLOAD_FILAMENT` refuse copy and mirror mode while a print is paused, but not otherwise. Loading T1 in copy mode ends with "Filament load routine for T1 complete" although no motor has turned. The same check is needed outside a pause. Patch 0015 adds it to our configurator, and [the text for RatOS](upstream-prs/filament-copy-mode.md) is ready. Fluidd keeps its own block, because it explains the problem before a macro runs.

### Contribution rules of vanilla Fluidd

From `CONTRIBUTING.md`, `AGENTS.md` and the templates at v1.39.0:

- The branch starts from `develop`, and the pull request title follows Conventional Commits.
- The first line of a commit has at most 50 characters. Every commit needs `Signed-off-by` with a real name and a reachable address, which accepts the Developer Certificate of Origin. The commits here already have both.
- Lint, format, type check and tests pass without warnings. New texts go only into `en.yaml`.
- A bug report asks for the version, browser, device, operating system, what happened, what was expected and how to reproduce it.
- **AI.** No rule for or against contributions written with AI was found, and none asks to disclose it. The repository has a guide for AI assistants, and about a third of its last 300 commits before v1.39.0 name Claude as co-author. Saying so in the pull request is still the owner's own rule.

## Changes compared with vanilla

A printer without `dual_carriage`, a theme folder or saved settings shows the same dashboard as vanilla. On its first start Fluidd asks once for `default.json`. The two builds were compared pixel by pixel. Since `c3d6f25d` a printer that can level its bed has one more button in the cross and bars controls. The settings page has one more row, the console height, and the dialogs for presets, macros and categories have the new options. The bed mesh card, which is off by default, has a Profiles button. While the layout is being edited, the Extruder card is listed on every printer, as vanilla does with its own unsupported cards.

New code is in its own files: `src/components/widgets/idex/`, `src/components/settings/idex/`, `src/store/filamentProfiles/`, `src/mixins/{idex,filamentCheck}.ts`, `src/util/{idex,custom-nav-links,filament-check,idex-spools,macro-visibility,ratos-settings,default-settings}.ts` and four single components. Vanilla files with more than ten changed lines, and the one with a bug fix:

| File | Lines added / removed | For |
|---|---|---|
| `settings/presets/PresetSettings.vue` | 47 / 30 | Sorting by drag and drop |
| `widgets/toolhead/ToolheadCard.vue` | 50 / 4 | Load dialog, names of cold hotends |
| `settings/macros/MacroCategoryDialog.vue` | 47 / 2 | Colour and hiding |
| `settings/console/ConsoleSettings.vue` | 34 / 0 | Console height |
| `widgets/macros/Macros.vue` | 27 / 3 | Hiding |
| `mixins/toolhead.ts` | 18 / 11 | Check of all driven extruders |
| `layout/AppBar.vue` | 27 / 1 | Logo |
| `store/socket/actions.ts` | 20 / 6 | Settings of a new installation, fix of the failed read |
| `widgets/toolhead/ZHeightAdjust.vue` | 26 / 0 | Z offset button |
| `settings/macros/MacroSettingsDialog.vue` | 20 / 1 | Hiding |
| `widgets/toolhead/ToolheadControlCross.vue` | 18 / 3 | Leveling button |
| `widgets/toolhead/Toolhead.vue` | 16 / 5 | Mode buttons, Extruder card |
| `store/macros/getters.ts` | 8 / 9 | Hiding |
| `widgets/filesystem/FileSystem.vue` | 20 / 2 | Filament check, spools before a print |
| `widgets/status/PrinterStatusCard.vue` | 14 / 2 | Filament check, spools before a print |
| `widgets/exclude-objects/ExcludeObjectsDialog.vue` | 11 / 1 | Map |
| `settings/presets/PresetDialog.vue` | 11 / 0 | Visibility |
| `store/config/actions.ts` | 11 / 0 | Order of presets |
| `widgets/bedmesh/BedMeshControls.vue` | 4 / 4 | Fix of the swapped questions |
| `locales/en.yaml` | 59 / 0 | Texts, all under `app.ratos` |

The rest are one to ten lines each: registration of cards, stores and types. New texts exist in English only; other languages fall back to it.

The `localStorage` keys `user-token-…`, `refresh-token-…` and `appInstances` are vanilla's. The login code was not touched.

## Install on the printer

**First install the fix for the startup crash** (bug 1 in [STATUS.md](STATUS.md)).

### 1. Get `fluidd.zip`

`ratos frontend fluidd` in our configurator fork does all of this by itself, see [cli-fluidd.md](cli-fluidd.md). By hand: take the file attached to the [release](https://github.com/Obramko/fluidd/releases/latest), or build it on the computer. In `upstream/fluidd-work`:

```bash
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -e CI=1 -v "$PWD:$PWD" -w "$PWD" node:26-bookworm bash -c 'npm i --prefix /tmp/pnpm pnpm@12.30.1 && export PATH=/tmp/pnpm/node_modules/.bin:$PATH && pnpm i --frozen-lockfile && pnpm run build'
```

```bash
rm -f fluidd.zip && (cd dist && zip -r ../fluidd.zip .)
```

```bash
scp fluidd.zip pi@PRINTER:/tmp/fluidd.zip
```

### 2. Keep the old version and the settings

On the printer:

```bash
cp -a ~/fluidd ~/fluidd.ratos-fork
```

```bash
sudo systemctl stop moonraker && cp -a ~/printer_data/database ~/printer_data/database.ratos-fork; sudo systemctl start moonraker
```

### 3. Replace the files

```bash
find ~/fluidd -mindepth 1 -delete && python3 -m zipfile -e /tmp/fluidd.zip ~/fluidd
```

### 4. Change `moonraker.conf`

Replace the present section, which has `repo: Rat-OS/fluidd`, with this one. `[update_manager FluiddTheme]` stays, because the sidebar links, the logo and the first settings come from that folder. A new installation needs the folder before Fluidd is opened for the first time. On this printer `ratos frontend fluidd-experimental` created it; elsewhere, clone it:

```bash
git clone https://github.com/Rat-OS/fluidd-theme ~/printer_data/config/.fluidd-theme
```

```ini
[update_manager Fluidd]
type: web
channel: stable
repo: Obramko/fluidd
path: ~/fluidd
info_tags:
	desc: Fluidd with the RatOS features
```

```bash
sudo systemctl restart moonraker
```

Changing only `repo:` does not work: Moonraker reads the repository from `release_info.json` in `~/fluidd` and would go on installing the old fork.

If the browser still shows the old version from its cache, press RELOAD in the message "New content available". Reloading the page yourself does not help.

Do not run `ratos frontend fluidd-experimental` afterwards. It installs RatOS's fork again.

### What happens to the saved settings

- Dashboards are kept. The old fork saved one for each number of columns; each screen size gets the closest one until you change it.
- Hidden macros, categories, presets and the filament list are kept. A category that was hidden for good is now hidden in all three states.
- The console height is kept if it was changed in the old fork. The default is vanilla's 300 pixels and was 400.

## Go back

```bash
find ~/fluidd -mindepth 1 -delete && cp -a ~/fluidd.ratos-fork/. ~/fluidd/
```

Put `repo: Rat-OS/fluidd` back into `moonraker.conf`. Restore the settings before the old fork is opened. It replaces all settings with those of the theme when one group is missing, see [Bugs](#bugs-of-the-ratos-fork). Restoring is also needed if macros, presets or the dashboard were changed in the meantime, because the old fork does not know the new form of the categories. This also takes back everything else Moonraker saved since then, such as the print history:

```bash
sudo systemctl stop moonraker && mv ~/printer_data/database ~/printer_data/database.new && cp -a ~/printer_data/database.ratos-fork ~/printer_data/database; sudo systemctl start moonraker
```

## Publish a release

Moonraker downloads the first file of the latest release. It compares the release's *name* with the version in `release_info.json` and finds the version to roll back to by its *tag*. All three must be the same, for example `v1.39.0-ratos.1`.

The first release needs no change: `package.json` already says `1.39.0-ratos.1`. The release has one file, `fluidd.zip`. Everything Moonraker needs is inside, `release_info.json` included.

**Once: the repository**

1. Fork fluidd-core/fluidd as `Obramko/fluidd`. The name has to be `fluidd`.

    ```bash
    gh repo fork fluidd-core/fluidd --clone=false
    ```

2. Push the branch and make it the default one. In `upstream/fluidd-work`:

    ```bash
    git remote add fork https://github.com/Obramko/fluidd.git && git push fork ratos/v1.39.0
    ```

    ```bash
    gh repo edit Obramko/fluidd --default-branch ratos/v1.39.0
    ```

3. Open the Actions tab and enable the workflows, which GitHub switches off in forks. Then disable "CI": on pushes to `develop` and `master` it would publish a container image under the owner's account.

    ```bash
    gh workflow disable CI -R Obramko/fluidd
    ```

**For each release**

1. Raise the number in `version` in `package.json` (`1.39.0-ratos.2`), commit it and push the branch. Leave this out for the first release.
2. Push a tag with the same version and a `v`. Actions have to be enabled before that, because the push of the tag starts the build.

    ```bash
    git tag -a v1.39.0-ratos.1 -m v1.39.0-ratos.1 && git push fork v1.39.0-ratos.1
    ```

3. Either let GitHub build it, or upload your own build, see below. Not both: the pushed tag always starts the workflow, which would replace an uploaded file. Cancel it with `gh run cancel` in that case, as for `ratos.2`.

   The workflow "Release (RatOS)" runs all checks, builds `fluidd.zip`, compares its version with the tag and creates a **draft**.
4. Read the draft and publish it. Only then does Moonraker see it. It must not be marked as a pre-release.

    ```bash
    gh release edit v1.39.0-ratos.1 -R Obramko/fluidd --draft=false --latest
    ```

Vanilla's own release workflow ignores these tags. Its tag filter was changed for that.

**Without Actions,** build `fluidd.zip` as in [step 1 of the installation](#1-get-fluiddzip), push the tag and create the release by hand:

```bash
gh release create v1.39.0-ratos.1 fluidd.zip -R Obramko/fluidd --verify-tag --title v1.39.0-ratos.1 --draft
```

## Move to the next vanilla version

For v1.40.0 as an example, with vanilla as the remote `origin`:

```bash
git fetch origin --tags && git switch -c ratos/v1.40.0 v1.40.0
```

```bash
git cherry-pick v1.39.0..ratos/v1.39.0
```

Conflicts are most likely in the files of the table above and in `package.json`, where the version becomes `1.40.0-ratos.1`. `components.d.ts` is generated: take either side, and the build writes it again. When vanilla has gained one of the features, skip that commit with `git cherry-pick --skip`.

Then run all checks and look at the dashboard:

```bash
pnpm i --frozen-lockfile && pnpm run lint:check && pnpm run format:check && pnpm run type-check && pnpm run test:unit && pnpm run build
```

## How it was checked

| Check | Vanilla v1.39.0 | This branch |
|---|---|---|
| Lint, format, type check, production build | Pass | Pass |
| Unit tests | 843 in 35 files, all pass | 991 in 45 files, all pass |

**Commits.** Every commit passes lint, format, type check and unit tests on its own. Six fixes have unit tests, and those tests were seen to fail without the fix.

**Interface.** The production build ran against the ported Klipper v0.14.0 with the RatOS macros and the V-Core 4 IDEX 500 configuration, without hardware, and a copy of the Moonraker that RatOS pins. A second printer had the V-Core 4 500 configuration with one toolhead. The buttons of the carried features were pressed, the G-code that arrived was recorded, and RatOS ran it: loading T1 and unloading T0 ran to the end, and the name and the type of the filament were stored for the right tool.

The first checks were made in Chrome. Its window then stopped drawing, so the later ones and most screenshots were made in a headless Chromium.

**Spools before a print.** Checked on 2026-12-30 with the same two simulated printers and a stand-in for Spoolman. On the IDEX printer a changed spool was written before the print started, and the hook switched to it during the print. A refused write did not start the print. Every warning except the unknown amount was tried in a wide and a narrow window, and Reprint opened the dialog too. On the printer with one toolhead, with `spool_id` in its macros, the old dialog looked the same pixel for pixel and sent the same commands as the build before. MMU and AFC were checked in unit tests only.

**Old settings.** The settings backup in RatOS's Fluidd theme was loaded into the database, with filament profiles added in the fork's format. There were no errors in the console, and the three-column dashboard appeared as it was saved.

**New installation.** With an empty database and the theme folder of RatOS, the three-column dashboard, the logo and the name "RatOS" appeared on the first start. A second start changed nothing. Settings with one group missing stayed as they were. Without `default.json` and with a broken one, Fluidd started like vanilla. With `force_logins: True` nothing was read or written before the login, and the settings came right after it.

**Leveling button.** Checked on 2026-12-30 on the simulated IDEX printer, in both styles, 1400 and 375 pixels wide. In the cross controls it was pressed: `Z_TILT_ADJUST` arrived, RatOS's macro ran, and the highlight went out.

**Phone.** The dashboard with RatOS's settings was opened 375 pixels wide. The round control of the Tool card is wider than that, in vanilla too.

**Updates.** The pinned Moonraker's updater ran against an imitation of GitHub on the same computer. It recognised the build, updated it to `ratos.2` and rolled it back to `ratos.1`. With the old files and the new `repo:` it kept the old fork.

Screenshots are in `build/fluidd-shots/`, the tools in `build/fluidd-port/`. Both folders are not in git.

### Not checked

- Anything on the real printer: movements, heating, Beacon, cameras.
- A real GitHub release and the workflow on GitHub.
- A real Spoolman server. The spools came from a small stand-in.
- A browser that still has the old fork in its cache.
- A real phone. Only the dashboard was looked at in a narrow window.

## What could be offered to vanilla Fluidd

Each as its own pull request; none is prepared.

| Change | Note |
|---|---|
| Check of all synced extruders before extruding | Small, useful for every printer with `SYNC_EXTRUDER_MOTION` |
| Custom sidebar links from `navi.json` | Mainsail reads a file of the same name |
| Z offset button, console height, order of presets, map in the Exclude Object dialog | Small and independent |
| Bed mesh profiles on the dashboard card | Medium |
| Hiding macros by print state | Medium |
| Load and Unload ask for their parameters | Would need a form that is not tied to RatOS |
| Fix of the failed read of the settings | `f8fea937`, see [Bugs](#bugs-of-the-ratos-fork) |
| Fix of the bed mesh questions | `37ca1f3f`, see [Bugs](#bugs-of-the-ratos-fork) |

The mode buttons, the Extruder card and the filament check depend on RatOS macros and should stay in the fork.
