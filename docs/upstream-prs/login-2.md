# feat(api): require a login if Moonraker requires one

> Not part of the PR text: this describes a security hole. Tell the maintainers privately first, and open the PR only when they agree. It builds on [login-1.md](login-1.md).
>
> Neither the private message nor the PR goes out before the fork has run on the printer. First replace the two places marked **[PRINTER: …]** with what was seen there. The private message also needs the Background section.

The configurator's API has no login. Whoever can reach the printer can write its configuration, flash its boards, reboot it and download its configuration files. `force_logins: True` in Moonraker closes Moonraker and Fluidd, but not this.

With this change the API needs a login whenever Moonraker does.

**On the server**

- Every route asks Moonraker whether the caller is logged in. For tRPC that is the whole router, so new procedures are protected as well. Only the pictures of printers and boards stay open.
- Whether a login is needed comes from Moonraker's `access.info`. The answer is remembered in an empty file in `RATOS_DATA_DIR`, so the API doesn't open when Moonraker is down.
- Programs on the printer that connect directly to port 3000 need no login. The `ratos` command line tool, the update scripts and the `kill` call of the image build work as before. nginx always names its client in `X-Real-IP`, so its visitors don't pass as local.
- Pages rendered on the server call the API without a login too, but don't pass as local either.

**In the browser**

- Requests to the API carry the login that Moonraker accepted. A refused request waits for the login form and is then repeated.
- Downloads are fetched with the login and then saved. I didn't use a cookie, because other websites could then use it.
- The file list of the debug zip loads when its window is opened. It used to hold up the whole page, the login form included.

**If no login is required,** the API answers everybody as before, and downloads are plain links. The only difference is when the file list of the debug zip is loaded.

**Limits**

- With `force_logins` off the API is as open as before, also to addresses outside `trusted_clients`.
- With `force_logins` on and Moonraker down, the debug zip can't be downloaded in the browser.
- A logout takes effect within 10 seconds, because valid logins are remembered for that long.
- If `allowed_hosts` is set in Moonraker, it must contain `localhost`.
- A proxy on the printer that sets neither `X-Real-IP` nor `X-Forwarded-For` would let its visitors pass as local. The nginx configuration of RatOS sets both.

**Testing:** 32 new tests; the existing suite gives the same result as before. I also ran the production build behind the nginx configuration of the RatOS image, with a stand-in for Klipper and a test user, on the Moonraker version RatOS pins (`71f9e67`) and a current one (`43264ce`), with `force_logins` on and off. On both I checked requests with and without a login, a forged `X-Real-IP`, a logout, and the command line tool. Only on the current one: a connection from another address, Moonraker stopped, and the debug zip in Chrome. Only on the pinned one: a token that expired while the page was open. On a printer: **[PRINTER: which of these were repeated there, and whether flashing a board and downloading compiled firmware worked with a login. Until then: none of this was tested.]**

**Background:** I maintain [a fork of the configurator](https://github.com/Obramko/RatOS-configurator/tree/v2.1.x-mainline-deployment) that runs RatOS 2.1.x on Klipper v0.14.0. This change was made for it, but it does not depend on the new Klipper: the API of RatOS as it is has no login either. The branch is based on the one of the first pull request, which starts from `v2.1.x-development`, and contains nothing else from the fork.

**Use of AI:** I used Claude Code to find the problem, write the change and the tests, run the checks above and draft this text. On my printer: **[PRINTER: what was seen there, or "not tested".]**
