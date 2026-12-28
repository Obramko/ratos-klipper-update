# feat(moonraker): make the configurator work when Moonraker requires a login

> Not part of the PR text: post it only after the fork has run on the printer, and first replace the two places marked **[PRINTER: …]** with what was seen there.
>
> The configurator's own API has no login, and this change makes it able to restart Klipper again when Moonraker requires one. That is left out of the public text on purpose: the maintainers are told privately first, see [login-2.md](login-2.md).

With `force_logins: True` and a Moonraker user, the configurator doesn't work at all. Moonraker then refuses every client without a login, trusted addresses and localhost included, and the configurator never sends one. The setup page keeps loading, Realtime Analysis can't connect, and Klipper isn't restarted after a configuration change, although the log says it was.

**In the browser**

- The page asks Moonraker for `server.info` first. Only if Moonraker answers "Unauthorized", it looks for a login.
- It uses the login that Fluidd saved for the same printer, so whoever is logged in to Fluidd sees no form. Fluidd's login is only read, never changed.
- Otherwise it shows a form. A login made there is forgotten when the tab is closed. The page also continues by itself when the user logs in to Fluidd in another tab.
- Nothing is loaded or saved before Moonraker accepts the page, so defaults can't overwrite the saved settings.
- The accelerometer stream gets a one-shot token before each start. The page's address has to be allowed in `cors_domains`, as before; the error message now says so.
- When the user logs out in another client, the page reloads and asks again.

**On the server**

- Requests go to Moonraker's Unix socket (`printer_data/comms/moonraker.sock`), which needs no login. HTTP is still used if there is no socket.
- Errors from Moonraker are now errors. A refusal used to count as a printer in the `error` state, in which Klipper may be restarted.
- The board version check leaves the board alone if Klipper couldn't be stopped.

**A fix that belongs here:** `migrations.ts` took any failed request for a database without a version and started the migrations again. The first one deletes every value that isn't JSON text, which is all of them after the first run. A single refused request could erase the saved settings. Only a 404 now means "no version".

**If no login is required,** nothing changes: no form, the same requests with one extra `server.info` on the websocket, nothing in the browser's storage. The form can appear with `force_logins: False` too, but only for addresses outside `trusted_clients`, where the configurator didn't work before either.

**New dependency:** `md5`. Fluidd names its saved logins by the md5 of the printer's address, and browsers have no md5 of their own. The package was already installed as a dependency of `copy-files-from-to`.

**Testing:** 59 new tests; the existing suite gives the same result as before. I also ran the production build behind the nginx configuration of the RatOS image, next to Fluidd 1.39.0, with a stand-in for Klipper and a test user. That was done with the Moonraker version RatOS pins (`71f9e67`) and with a current one (`43264ce`), with `force_logins` on and off: own login, wrong password, login and logout in Fluidd, an expired token, the accelerometer stream, the restart after saving a configuration. On a printer: **[PRINTER: which of these were repeated there, with which Moonraker version, and whether Realtime Analysis worked with a real accelerometer. Until then: not tested.]**

**Background:** I maintain [a fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment) that runs RatOS 2.1.x on Klipper v0.14.0. This change was made for it, because I want to use it with `force_logins: True`. It does not depend on the new Klipper: RatOS as it is doesn't work with that setting either. The branch is based on `v2.1.x-development` and contains nothing else from the fork.

**Use of AI:** I used Claude Code to trace the cause, write the change and the tests, run the checks above and draft this text. On my printer: **[PRINTER: what was seen there, or "not tested".]**
