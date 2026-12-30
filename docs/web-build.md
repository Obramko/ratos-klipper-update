# Building the web app for the fork

`scripts/build-configurator-web.sh` builds the configurator from RatOS's source and makes the commit that printers follow.

**Result**

- A build without our changes matches RatOS's own v2.1.3. Every difference is explained below.
- With all patches, the shaper fix, the login and the choice of Fluidd versions it builds, starts and works in a container like the printer: Debian 11, Node 18.
- Published on 2026-12-30 as `762192bf`, source `source/mainline-762192bf`. It comes after `a3ea9e31` (2026-12-28), and a printer gets it with a normal `git pull`. New in it: patches 0017 and 0018 and a cleaner output of `ratos frontend`.
- RatOS's own update script broke the web app after a normal update. Patch 0016 prevents that, see [The pnpm problem](#the-pnpm-problem).

Not checked: a real printer, its ARM processor, and the pages with a real Moonraker.

## Build and publish

```bash
scripts/build-configurator-web.sh
tests/web/run_app.sh
tests/web/test_update.sh
tests/web/test_hook.sh
```

This takes about 15 minutes: the build 2 to 4.5, `test_hook.sh` 8 to 10, the other two about one. The very first build has to download the packages and takes up to 7. It needs docker, the network, 2 to 3 GB of free memory and 3 GB of disk in `build/web`. Do not run two builds at once. `build-klipper-fork.sh` must have run.

Publish exactly the commit that was checked. A second build is never the same byte for byte, see below.

```bash
git -C build/web/fork push https://Obramko@github.com/Obramko/RatOS-configurator.git v2.1.x-mainline-deployment
```

The configurator is under the GPL, so the source of a published build must be public too. The script keeps it in the branch `source`. A tag never needs a forced push:

```bash
git -C build/web/fork push https://Obramko@github.com/Obramko/RatOS-configurator.git source:refs/tags/source/mainline-$(git -C build/web/fork rev-parse --short=8 v2.1.x-mainline-deployment)
```

Then set `CONFIGURATOR_FORK_PUBLISHED_COMMIT` in `fork.conf` to the new commit.

The build fetches the published commit without its files. If the script then says `could not fetch … from promisor remote`, its last line shows 0 changed files, which is wrong, and `test_update.sh` would stop. Fetch the missing files from the fork first; `git rev-list --objects --missing=print '<published commit>^{tree}'` lists them.

## What goes in

1. RatOS's source commit, `CONFIGURATOR_SOURCE_COMMIT` in `fork.conf`
2. `configurator/patches/*.patch`: Klipper modules, configuration, scripts
3. `configurator/web-patches/*.patch`: the web app
4. The branches in `configurator/web-branches`, each with the commit its tip must have

The script stops if a patch or a branch does not apply, if a branch has moved, if RatOS changed its build workflow, or if `moonraker.conf` points at another Klipper than the one built here.

The branch now is `feat/cli-fluidd-versions`: the choice of Fluidd versions, on top of the Moonraker login. A branch brings all its commits since RatOS's source, so there must be only one line for branches that stand on each other, the last one. With a line for the login as well, the build stops because the same changes come twice. When a branch gets new commits, put its new tip into the file:

```bash
git -C upstream/ratos-configurator rev-parse feat/cli-fluidd-versions
```

The login needs the new package `md5` at run time. `git pull` installs it through RatOS's hook. `git checkout`, which step 4 of `UPGRADE.md` uses, runs no hook, so that step has a line that installs the packages. Without it the configurator's API answers with error 500.

## The pnpm problem

After every `git pull` RatOS's hook runs `npm update -g npm pnpm`. That installs the newest pnpm. Since version 11 (April 2026) pnpm ignores the field `pnpm` in `package.json`, notices that the lockfile no longer fits, and stops with `ERR_PNPM_LOCKFILE_CONFIG_MISMATCH`. `pnpm start` stops as well, so the web app does not come up. Klipper is not affected.

**Only 64-bit systems are affected.** pnpm 11 needs Node 22, and RatOS has Node 18, so npm picks pnpm 12. That is a compiled program, and there is none for 32-bit ARM. RatOS's image for the Raspberry Pi is 32-bit: there npm stops with `pnpm does not ship a prebuilt binary for linux-arm` and puts the old versions back. The hook goes on with the old pnpm, and the web app starts.

- **The owner's printer** (looked at on 2026-12-28, nothing changed): 32-bit, pnpm 10.30.3 and npm 10.9.5 from March, although RatOS updated itself on 2026-11-10. The configurator works.
- **In a container** with the same versions and Node reporting 32-bit ARM, `npm update -g npm pnpm` fails with that message and both versions stay. `npm install -g pnpm@9` from patch 0016 works there.
- **RatOS's image for the CB1** is 64-bit: [its build settings](https://github.com/Rat-OS/RatOS/blob/v2.1.x/config/armbian/CB1) say `arm64`. It is the only 64-bit image of 2.1.0; for the Raspberry Pi the last ones were 2.0.0 and 2.0.1. The problem was not tried on a real CB1. Nobody seems to have reported the problem to RatOS, and we don't either (owner, 2026-12-28): it cannot be reproduced on the owner's printer.

This is a bug in RatOS, not in the port. Patch 0016 makes the scripts install pnpm 9, which RatOS builds with. The hook is a link into the configurator, so already the first update that brings the patch runs the repaired script.

`tests/web/test_hook.sh` runs RatOS's real scripts in a 64-bit container, for an update of the version published first (`c61bcef6`), for the switch from RatOS's own v2.1.3 with the commands of `UPGRADE.md`, and for the way back with those of `ROLLBACK.md`:

| Start | pnpm before | Without patch 0016 | With it |
|---|---|---|---|
| `c61bcef6`, `git pull` | 9.15.9 | the hook installs 12.31.0, the web app does not start | starts |
| `c61bcef6`, `git pull` | 12.31.0 | not run | starts |
| RatOS v2.1.3, `UPGRADE.md` | 9.15.9 | not run | starts |
| RatOS v2.1.3, `UPGRADE.md` | 12.31.0 | the web app does not start | starts |

The last row also needs `sudo npm install -g pnpm@9` in step 4 of `UPGRADE.md`, because the checkout runs no hook. `ROLLBACK.md` has the same line: with it, the web app of v2.1.3 starts after the way back, with pnpm 9 and with pnpm 12 before it.

RatOS's update script says "completed successfully" even if the web app was not running and no Klipper module was linked. So `UPGRADE.md` checks the links as well.

To repair a printer that has it:

```bash
sudo npm install -g pnpm@9 && cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false && sudo systemctl restart ratos-configurator
```

## How RatOS builds

`.github/workflows/publish-v2.1.x.yml` runs after every change of `v2.1.x`:

1. Node 18, pnpm 9.1, `pnpm install --frozen-lockfile`
2. `pnpm build` for the web app, `pnpm build:cli` for the `ratos` command
3. Delete the sources of the web app (`app`, `components`, `server` and so on) from `src/`, rename `src/` to `app/`, correct one path in `.env`
4. Commit everything except `.github` to `staging/v2.1.x-deployment-2`. After a review it becomes `v2.1.x-deployment-2`, which printers follow

v2.1.3 was built from `9a820c03`. Our script does the same steps in the same versions and under the same path as on GitHub, because the path ends up in the files.

## Our build against RatOS's

```bash
scripts/build-configurator-web.sh --unchanged
.venv/bin/python tests/web/compare_deployment.py build/web/unchanged HEAD 20e582a9ff84c31bafd2f1db2f1b9921be7e6f57
```

| Files | Difference |
|---|---|
| 1398 | None. All of `configuration/`, the `ratos` command and the server code of the web app are among them, except two files with the name of the font |
| 3 | Random build id and keys, new in every build |
| 29 | Names. A file is named after its content, and the font's name is part of the content |
| 22 | Same entries in another order |
| 9 | Same code, but webpack numbered some modules differently or listed them in another order |
| 2 | Source maps: the sources and their text are the same |
| 2 + 7 | Style sheets and files of the font Inter. The build downloads it from Google, which has a newer version now |
| 1 | Number of processors of the computer |
| 1 | Log with the times of the build |

The numbers vary a little from build to build: webpack numbers modules in the order in which it happens to finish reading them. Two builds of the same source differed in 82 files and get different commit ids. `compare_deployment.py` tells whether they are the same apart from that.

The order in which the disk lists files also changed how the server code was split into files. RatOS's own builds had 115 or 135 such files, depending on the build. `scripts/sorted-readdir.cjs` sorts the lists, so our builds get the 115 of v2.1.3.

## The shaper fix

`configurator/web-patches/0001` gives Realtime Analysis the formulas of Klipper v0.14.0 for `ei`, `2hump_ei` and `3hump_ei`. `tests/test_shapers.py` runs the page's code in Node and compares it with `shaper_defs.py` at 6 frequencies and up to 8 damping ratios for each shaper. Before the patch 138 points differed, all of them of these three shapers. Now there are none. The new numbers are in the built files. The analysis page itself was not opened with a real measurement.

## The VAOC video

`configurator/web-patches/0002` closes the video connection when one leaves the VAOC page or closes its tab. RatOS's page never does that, and camera-streamer then goes on sending to nobody, one stream more for every visit, until `crowsnest` is restarted. How it was found and why it matters for homing: [homing-timeout.md](homing-timeout.md#the-camera).

`tests/web/test_vaoc_video.sh` runs the page's code in Chromium against the version of camera-streamer that is on the owner's printer, and counts the packets the camera sends. With RatOS's code the stream goes on after leaving for another page of the configurator, closing the tab, and leaving while it connects. With the patch it stops each time.

Not covered: a browser that quits or crashes, and a computer that goes to sleep or loses the network. The page can't say goodbye then. Newer versions of camera-streamer have a keep-alive check for that, the one RatOS installs (`f1627aa`, December 2023) does not. After that, restart `crowsnest`.

Not tested on a printer. The patch is not in the published build yet.

## What the checks do

- `run_app.sh` installs the packages like the printer does, starts the configurator with the settings of a V-Core 4 IDEX, asks its API, compares the generated `RatOS.cfg` with the one in `tests/config`, runs `ratos`, and opens all nine pages in Chromium with a stand-in for Moonraker. `/analysis` and `/toolhead` only start ("starts" in the output): they need toolheads saved by the wizard. RatOS's own build shows the same there.
- `test_update.sh` publishes to a local copy with a normal push and updates a clone at `c61bcef6` with a normal pull.

- `test_hook.sh` updates a printer with RatOS's own hook and scripts, and follows `UPGRADE.md` and `ROLLBACK.md` with the commands as they are written there, except `ratos frontend`, see [The pnpm problem](#the-pnpm-problem). Then it checks pnpm, the commits of the configurator and of Klipper, the links to the modules, the web app and `ratos`. GitHub is a local copy and `systemctl` a stand-in that starts only the configurator. The system packages are installed beforehand.

- `test_vaoc_video.sh`: see [The VAOC video](#the-vaoc-video). It takes about a minute, the first run a few more to build camera-streamer. It needs a finished build and the browser image that `run_app.sh` makes.

None of them is part of `run_all.sh`. `tests/test_shapers.py` is.

## After a new RatOS release

1. Find the two commits: the tip of `v2.1.x-deployment-2`, and the tag `source/v…` it was built from.
2. Put them into `fork.conf` as `CONFIGURATOR_COMMIT` and `CONFIGURATOR_SOURCE_COMMIT`, then run the line below. It downloads the new sources, which the build itself does not do.

   ```bash
   scripts/fetch-upstreams.sh && (source fork.conf && scripts/export-configurator-src.sh "$CONFIGURATOR_SOURCE_COMMIT" build/configurator-src)
   ```

3. Build with `--unchanged` and compare, as above. The last line must say `0 not explained`. If the script says that RatOS changed how it builds, adapt it first.
4. Build the fork. If a patch no longer applies, the script names it. Drop it if RatOS has fixed the same thing. A branch has to be rebased in `upstream/`, then its commit in `configurator/web-branches` updated.
5. Run `rebuild.sh`, `tests/run_all.sh` and the three checks, then publish as above.

The commit then has two parents: the version published before, and RatOS's new one. Printers still update with a normal pull. This was tried with a made-up release.
