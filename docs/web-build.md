# Building the web app for the fork

`scripts/build-configurator-web.sh` builds the configurator from RatOS's source and makes the commit that printers follow. It replaces the overlay that `scripts/build-configurator-fork.sh` puts on RatOS's finished build. The overlay cannot change the web app.

**Result**

- A build without our changes matches RatOS's own v2.1.3. Every difference is explained below.
- With patches 0001 to 0015, the shaper fix and the login it builds, starts and works in a container like the printer: Debian 11, Node 18.
- The new commit comes after the one published now (`c61bcef6`). A printer gets it with a normal `git pull`.
- **Before publishing, decide about pnpm.** RatOS's own update script breaks the web app after a normal update. See [The pnpm problem](#the-pnpm-problem).

Not checked: a real printer, its ARM processor, and the pages with a real Moonraker.

## Build and publish

```bash
scripts/build-configurator-web.sh
tests/web/run_app.sh
tests/web/test_update.sh
```

This takes about five minutes: the build 2 to 4.5, the two checks about one. The very first build has to download the packages and takes up to 7. It needs docker, the network, 2 to 3 GB of free memory and 3 GB of disk in `build/web`. Do not run two builds at once. `build-klipper-fork.sh` must have run.

Publish exactly the commit that was checked. A second build is never the same byte for byte, see below.

```bash
git -C build/web/fork push https://github.com/Obramko/RatOS-configurator.git v2.1.x-mainline-deployment
```

The configurator is under the GPL, so the source of a published build must be public too. The script keeps it in the branch `source`. A tag never needs a forced push:

```bash
git -C build/web/fork push https://github.com/Obramko/RatOS-configurator.git source:refs/tags/source/mainline-$(git -C build/web/fork rev-parse --short=8 v2.1.x-mainline-deployment)
```

Then set `CONFIGURATOR_FORK_PUBLISHED_COMMIT` in `fork.conf` to the new commit, and update the commit id in `UPGRADE.md`.

## What goes in

1. RatOS's source commit, `CONFIGURATOR_SOURCE_COMMIT` in `fork.conf`
2. `configurator/patches/*.patch`: Klipper modules, configuration, scripts
3. `configurator/web-patches/*.patch`: the web app
4. The branches in `configurator/web-branches`, each with the commit its tip must have

The script stops if a patch or a branch does not apply, if a branch has moved, if RatOS changed its build workflow, or if `moonraker.conf` points at another Klipper than the one built here.

The login is in, with `feat/configurator-api-login` at `44570feb`. That branch contains `feat/moonraker-login`. When a branch gets new commits, put the new tip into `configurator/web-branches`. To add another branch, add a line at the end. If it is based on the login, only its own commits are added:

```bash
echo "feat/cli-fluidd-versions $(git -C upstream/ratos-configurator rev-parse feat/cli-fluidd-versions)" >> configurator/web-branches
```

The login needs the new package `md5` at run time. `git pull` installs it through RatOS's hook. `git checkout`, which step 4 of `UPGRADE.md` uses, does not, and then the configurator's API answers with error 500. So step 4 needs this line before the restart:

```bash
cd ~/ratos-configurator/app && pnpm install --frozen-lockfile --config.confirmModulesPurge=false
```

## The pnpm problem

After every `git pull` RatOS's hook runs `npm update -g npm pnpm`. That installs the newest pnpm. Since version 11 (April 2026) pnpm ignores the field `pnpm` in `package.json`, notices that the lockfile no longer fits, and stops with `ERR_PNPM_LOCKFILE_CONFIG_MISMATCH`. `pnpm start` stops as well, so the web app does not come up. Klipper is not affected.

| Build | pnpm | Packages | Web app |
|---|---|---|---|
| RatOS's own v2.1.3 | 12.31.0, what the hook installs | fails | does not start |
| Fork | 10.34.10 | ok | ok |
| Fork with the login | 9.15.9 | ok | ok |

This is a bug in RatOS, not in the port. All of it was run in the container, not on a printer. It matters here because every update of the fork goes through this hook. The first switch in `UPGRADE.md` does not, as `git checkout` runs no hook.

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

## What the checks do

- `run_app.sh` installs the packages like the printer does, starts the configurator with the settings of a V-Core 4 IDEX, asks its API, compares the generated `RatOS.cfg` with the one in `tests/config`, runs `ratos`, and opens all nine pages in Chromium with a stand-in for Moonraker. `/analysis` and `/toolhead` only start ("starts" in the output): they need toolheads saved by the wizard. RatOS's own build shows the same there.
- `test_update.sh` publishes to a local copy with a normal push and updates a clone at `c61bcef6` with a normal pull.

Both are not part of `run_all.sh`. `tests/test_shapers.py` is.

## After a new RatOS release

1. Find the two commits: the tip of `v2.1.x-deployment-2`, and the tag `source/v…` it was built from.
2. Put them into `fork.conf` as `CONFIGURATOR_COMMIT` and `CONFIGURATOR_SOURCE_COMMIT`, then run the line below. It downloads the new sources, which the build itself does not do.

   ```bash
   scripts/fetch-upstreams.sh && (source fork.conf && scripts/export-configurator-src.sh "$CONFIGURATOR_SOURCE_COMMIT" build/configurator-src)
   ```

3. Build with `--unchanged` and compare, as above. The last line must say `0 not explained`. If the script says that RatOS changed how it builds, adapt it first.
4. Build the fork. If a patch no longer applies, the script names it. Drop it if RatOS has fixed the same thing. A branch has to be rebased in `upstream/`, then its commit in `configurator/web-branches` updated.
5. Run `rebuild.sh`, `tests/run_all.sh` and the two checks, then publish as above.

The commit then has two parents: the version published before, and RatOS's new one. Printers still update with a normal pull. This was tried with a made-up release.
