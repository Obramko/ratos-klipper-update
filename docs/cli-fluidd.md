# Choosing a version of Fluidd

In our fork, `ratos frontend` can install three versions of Fluidd and switch between them and Mainsail.

| Command | Installs | Channels |
|---|---|---|
| `ratos frontend fluidd` | ours, from `Obramko/fluidd`: vanilla with the RatOS features, see [fluidd-port.md](fluidd-port.md) | stable |
| `ratos frontend fluidd-vanilla` | the official one, from `fluidd-core/fluidd` | stable, beta |
| `ratos frontend fluidd-experimental` | RatOS's fork, from `Rat-OS/fluidd` | stable, beta |
| `ratos frontend mainsail` | nothing, it switches back to Mainsail | stable, beta |

The channel is optional, for example `ratos frontend fluidd-vanilla beta`. As before, it only decides where Moonraker looks for later updates. The command itself always installs the latest stable release.

The code is on the branch `feat/cli-fluidd-versions` of the configurator, in `upstream/login/3`. It stands on `feat/configurator-api-login`, because it uses that branch's connection to Moonraker, which also works with `force_logins: True`. `mainsail` was not changed.

## What a Fluidd command does

1. Downloads the latest release and checks it: the archive must be intact, contain Fluidd, and name the right repository in `release_info.json`. Moonraker takes the repository for updates from that file.
2. Saves Fluidd's settings to `~/printer_data/config/fluidd-settings-<date>_<time>.json`. The settings themselves are never changed.
3. Clones RatOS's Fluidd theme if it is missing. All three versions use it.
4. Replaces `~/fluidd` by renaming folders.
5. Enables Fluidd in nginx, tests the nginx configuration and reloads it.
6. Writes `[update_manager Fluidd]` and `[update_manager FluiddTheme]` to `moonraker.conf`, once each, and restarts Moonraker.

Running the same command again installs the latest release again.

**In a browser that had Fluidd open before,** the old version stays until you press RELOAD in the message "New content available". Reloading the page yourself doesn't change it, however often you do it. The command's own advice to reload twice is wrong.

**If anything fails,** or you press Ctrl+C, the previous version, the nginx links and `moonraker.conf` are put back. Only the settings file stays. If even that fails, the message says what is wrong and where the previous version is.

**The commands need a running Moonraker,** because the settings come from it. If it is stopped, they stop before changing anything.

## Going back to older settings

Ours reads the settings of the other two. The other two don't know everything ours writes, and RatOS's fork replaces all settings with those of the theme if one group is missing. So after switching from ours to another version, the dashboard or the macro categories can look different.

To get the old settings back, open Settings > General in Fluidd, press Restore and choose the file. It can be downloaded from the configuration files in any of the interfaces. Restoring writes back every group in the file; groups that are not in it stay as they are.

The files are not deleted automatically. The debug zip leaves them out.

## Things to know

- **First release of ours:** `v1.39.0-ratos.1`, published on 2026-12-28.
- **Files you added to `~/fluidd`** are gone after a switch, as after an update by Moonraker.
- **Rollback in the update manager.** Moonraker remembers the version from before its own last update, and its repository. Right after a switch, its Rollback button can therefore bring back a version from the other repository. Use the `ratos` command to switch.
- **Moonraker is restarted,** as before. Don't switch during a print.

## If you used RatOS's command before

RatOS's own `fluidd-experimental` could not be run twice: it kept the old files and then stopped at the nginx link. After a change to Mainsail and back, it also left lines starting with `desc: Experimental:` behind in `moonraker.conf`. Moonraker attaches such a line to the option above it and then shows a warning, or doesn't start. The new commands remove these lines.

## What was tested

In a container with the real nginx, the pinned Moonraker with `force_logins: True` and a user, and local builds of the three versions instead of the downloads:

- **All 16 switches** between the four commands, including each one twice. After each: the files, the nginx links, the page nginx serves, `moonraker.conf`, the repository, version and channel in Moonraker's update manager, and that the settings are unchanged.
- **Ten failures,** each on a first installation and on top of RatOS's fork: no release, `beta` of ours, a damaged download, a build of another repository, nginx refusing its configuration, nginx not reloading, Moonraker not restarting, Moonraker stopped, and Ctrl+C during the download and during Moonraker's restart. Each time everything was as before.

On 2026-12-28 again with the published tool (`a3ea9e31`), the network on and the real releases, in this order: RatOS's fork, ours, vanilla, ours, RatOS's fork.

- After each switch Moonraker showed the right repository and version, no new warning and, once it had refreshed, no update. Until then, about half a second after its restart, it can still name the latest version of the previous repository.
- A settings file from the command, given to Restore in our Fluidd, brought the changed settings back.
- **Known flaw:** the command also prints the output of `wget` and `nginx -t`, among it a long download address. That is harmless. `$$({ nothrow: true })` drops the `quiet` of `$$`; `.nothrow()` after the command keeps it.

Not tested: a real printer, systemd (a stand-in), and an update or a rollback by Moonraker after a switch.
