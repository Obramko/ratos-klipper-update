# RatOS configurator with Moonraker logins

The research of 2026-12-27, and since 2026-12-28 what was built from it: see [Implementation](#implementation). Sections 1 to 5 describe the configurator without these changes. The question: how to make the configurator, its VAOC page and its Realtime Analysis page work when Moonraker requires a login, preferably by using the login the user already has in Fluidd.

## Short answer

- **Why it fails.** With `force_logins: True` and at least one user, Moonraker ignores `trusted_clients` completely, localhost included. The configurator never sends a credential, so all its Moonraker traffic is refused: the page's websocket and HTTP calls, the accelerometer socket, and the configurator server's own calls to `localhost:7125`.
- **Can it use Fluidd's login?** Yes. It is in `localStorage`, not in a cookie. RatOS serves Fluidd at `/` and the configurator at `/configure` on the same origin, so the configurator page can read it. This was tried in Chrome with a real Fluidd build and it works for both sockets.
- **Recommendation.** Reuse Fluidd's login read-only, and show the configurator's own login form when there is none. The configurator's server should talk to Moonraker over its Unix socket. That is about 350 lines for the browser side and 130 for the server side, plus tests.
- **Separate from that:** the configurator's own API has no login at all. Moonraker's login does not cover it today, and none of the browser-side designs change that. Covering it is a third step of about 120 lines.

## Versions and evidence

| Code | Commit | Referred to as |
|---|---|---|
| Rat-OS/RatOS-configurator, `v2.1.x-development` | `9a820c03` | paths starting with `src/` or `configuration/` |
| Arksine/moonraker pinned by RatOS (0.9.3, 2024-09-05) | `71f9e67` | "pinned Moonraker" |
| Arksine/moonraker, current master | `43264ce` | "current Moonraker" |
| fluidd-core/fluidd 1.39.0 | `2851711` | "Fluidd" |
| Rat-OS/fluidd, `ratos-experimental` (1.31.0-37) | `0c0ff89` | "RatOS's Fluidd fork" |
| mainsail-crew/mainsail | `2cc7cd8` | "Mainsail" |
| Rat-OS/RatOS image, `v2.1.x` | `5ac3486` | "RatOS image" |

**[run]** marks a claim proven by running it, **[read]** one taken from source or documentation.

The runs used both Moonraker versions from source on localhost, a small fake Klipper API socket, a throwaway user, and nginx with the RatOS image's site file (only paths and listen addresses changed). The configurator itself was **not** run. A stand-in page at `/configure` made the same kinds of calls, from a page with the same COOP and COEP headers and with the accelerometer socket in a web worker. No real printer was involved; it did not answer from here during this work.

## 1. What fails today

### The rule in Moonraker

`authenticate_request` checks, in this order: JWT, one-shot token, API key, then `force_logins`, then `trusted_clients` (pinned `moonraker/components/authorization.py:850-896`). If `force_logins` is on and a user exists, it returns 401 before it looks at the address (lines 881-886). The [configuration reference](https://moonraker.readthedocs.io/en/latest/configuration/#authorization) says the same.

| Setting | Untrusted browser | Trusted browser | Configurator server on localhost |
|---|---|---|---|
| `force_logins: False` | refused | works | works if `127.0.0.1` is in `trusted_clients` |
| `force_logins: True`, no user created | refused | works | same as above |
| `force_logins: True`, a user exists | refused | **refused** | **refused** |

All rows except the second are [run]. So the assumption that the server calls keep working because localhost is trusted **does not hold** under forced logins. RatOS ships `trusted_clients` with localhost and the private ranges, and no `force_logins`, which is why most users never see this.

### Every call site

| Place | Call | Result under forced logins |
|---|---|---|
| `src/moonraker/hooks.tsx:42,90` | `ws://<host>/websocket`, no `server.connection.identify` | The socket opens, every request returns "Unauthorized" [run]. The hook treats an open socket as "connected" (`hooks.tsx:260-271`), so the badge probably says so too [read]. |
| `src/moonraker/hooks.tsx`, `getItem` | reads saved settings | The error is swallowed and `null` returned. The page then shows an empty, unconfigured printer [read]. |
| `src/moonraker/migrations.ts:17-206` | `fetch` to `/server/database/item` | 401 [run]. Harmless now, dangerous with a partial fix; see Risks. |
| `src/app/analysis/hooks.tsx:62` and `_worker/adxl345-stream.ts:87` | `ws://<host>:7125/klippysocket` from a worker | Handshake refused with 401 [run]. |
| `src/app/analysis/analysis.tsx:252` | `fetch` of `square_corner_velocity` | 401; the recording is saved without the value [read]. |
| `src/server/helpers/klipper.ts:19` | print state | 401, reported as state `error` [read]. |
| `src/server/helpers/klipper.ts:88,122` | restart Klipper or a service | 401, but `fetch` does not throw on 401, so the log says "sent successfully" and the function returns `true` [read]. |
| `src/server/routers/mcu.ts:298,309` | stop and start Klipper around a firmware version check | 401, ignored. The check then runs while Klipper still holds the board [read]. |
| `src/pages/api/debug-zip.ts:81` | console history | The zip contains the 401 message instead [read]. |

Not affected:

- **VAOC's camera.** It uses `/webcam`, which nginx proxies straight to the camera without Moonraker (`src/app/calibration/hooks.ts:24-30`). The rest of the VAOC page needs the websocket, for movement and for its settings.
- **Print history thumbnails.** Moonraker serves `.png` and `.jpg` without a login (pinned `application.py:79,580-586`).
- **Flash scripts.** They stop Klipper themselves (`configuration/scripts/flash-path.sh:17`). No shell script in `configuration/scripts` calls Moonraker.

One result deserves attention: `queryPrinterState` turns the 401 into `error`, and `error` is on the list of states in which it is safe to go on (`mcu.ts:285-291`). **With forced logins the "printer is busy" guard on the board version check therefore does nothing** [read].

### `cors_domains`

The accelerometer socket goes to port 7125, which is another origin than the page. Moonraker accepts it only if the page's origin matches `cors_domains`, or is an IP address inside `trusted_clients`. A valid token does not replace this: the handshake returned 403 for an unlisted origin [run]. Opening the configurator by a bare IP address therefore needs an entry such as `http://<that address>`.

## 2. What Moonraker accepts

| Credential | HTTP | `/websocket` | `/klippysocket` |
|---|---|---|---|
| JWT in `Authorization: Bearer` or `X-Access-Token` | yes | browsers cannot set it | browsers cannot set it |
| JWT in `?access_token=` | yes [read] | yes [run] | yes [run] |
| `?token=<one-shot>` | yes [read] | yes [run] | yes [run] |
| API key in `X-Api-Key` | yes [run] | browsers cannot set it | browsers cannot set it |
| `server.connection.identify` with `access_token` or `api_key` | n/a | yes [run] | impossible: messages go straight to Klipper |
| `access.login` over the socket | n/a | yes [read] | impossible |

Moonraker's documentation tells applications to use a [one-shot token for the bridge socket](https://moonraker.readthedocs.io/en/latest/external_api/introduction/#bridge-websocket).

- **Lifetimes** [read]: access token 1 hour, refresh token `login_timeout` days (90 by default), one-shot token 5 seconds and one use.
- **Refresh** returns a new access token only. The refresh token stays the same and can be used again [run].
- **Expiry does not close anything.** Both sockets kept working after the token expired; a new connection or HTTP call needs a fresh one [run, with a 4 second lifetime].
- **Logout** makes `/websocket` anonymous at once. An open `/klippysocket` keeps streaming [run]. That is a gap in Moonraker, not in the configurator.
- **`identify` works once per connection.** After a failure it can be retried on the same socket; after a success it returns "Connection already identified" [run].
- **A one-shot token is tied to the client.** Pinned Moonraker compares the IP address. Current Moonraker also compares the proxy, origin and host, so a token fetched through nginx is refused on port 7125, while one fetched from port 7125 works on both versions [run].
- **Tokens in URLs reach `moonraker.log`** [run], and the debug zip includes that log. This is the reason to prefer the one-shot token to `?access_token=`.

## 3. Where the login is stored

**Fluidd** uses `localStorage` and sets no cookie for this:

- `user-token-<hash>` and `refresh-token-<hash>`, where `<hash>` is `md5(apiUrl)` (`src/store/config/getters.ts:111-121`, `src/store/auth/helpers.ts:16-19`).
- `appInstances` lists the known printers with `apiUrl` and `active` (`src/globals.ts:260`).

RatOS's Fluidd fork uses the same names and the same hash [read].

`apiUrl` is not always the page's address. On first start Fluidd tries both `http://<host>` and `http://<host>:7125` and keeps whichever answers first (`src/init.ts:67-98`). The configurator should therefore look through `appInstances` first and then try both addresses.

**Mainsail** has no user login: it identifies without a token (`src/store/server/actions.ts:116`) and stores no token. With Mainsail alone there is nothing to reuse, so an own login form is needed.

**Same origin?** RatOS's nginx site listens on port 80 and serves the frontend at `/`, Moonraker at `/websocket`, `/server`, `/access` and so on, cameras at `/webcam*`, and the configurator at `/configure`. The RatOS command that installs Fluidd copies this file and replaces Mainsail's site, so Fluidd gets the same port (`src/cli/commands/frontend.tsx:219-237`). The configurator page therefore sees Fluidd's storage [run]. Web workers have no `localStorage`, so the page must pass the URL to the worker, as it already does.

| Situation | Effect |
|---|---|
| Fluidd opened as `http://name.local`, configurator by IP address | Different origins, login not visible. Fall back to the form. |
| Fluidd on another port than the configurator | Same. |
| Hosted Fluidd (`app.fluidd.xyz`) | Same. |
| https | The configurator is already broken there: `ws://` and `http://` are hard-coded and the port is dropped (`src/helpers/util.ts:2-8`), so browsers block it as mixed content [read]. |

## 4. Is reusing Fluidd's token sound?

Yes, if the configurator only reads it.

- **No fight over refresh.** The refresh token does not rotate and old access tokens stay valid, so two applications can refresh independently. Neither logs the other out [run].
- **A second login of the same user is safe.** It reuses the user's signing key; tokens from the first login stay valid [run].
- **Logout is shared.** `/access/logout` deletes the user's signing key, which ends every session of that user on every device [run]. A "log out" button in the configurator should only forget its own tokens and never call this endpoint.
- **After a logout in Fluidd** the configurator's requests fail and it must ask for a login. Moonraker sends `notify_user_logged_out` for this.
- **Several users.** Fluidd keeps one login per printer and browser profile; the configurator acts as that user. Moonraker has no roles, so every user has full access. If somebody switches user in Fluidd, an open configurator page stays the old user until it reloads or reacts to the `storage` event.
- **Nobody logged in to Fluidd.** No keys, so the form appears.
- **Several printers in one Fluidd.** Only use an instance whose host is the configurator's own host. Otherwise the token of another printer would be sent to this one.
- **It depends on Fluidd's internals.** The names are not a public interface. If they change, the user sees the login form, not a broken page.

## 5. Designs

### A. Reuse Fluidd's login, own form as fallback (recommended)

The page looks for a Fluidd login, refreshes it if needed, identifies on the websocket, adds a header to its HTTP calls and gets a one-shot token for the accelerometer socket. Without a usable login it shows a form that calls `/access/login` and keeps the result under its own key.

*Security:* no new access. Any script on this origin can already read Fluidd's tokens. The visitor still needs a valid login.

### B. Own login only

The same without the lookup. It saves about 40 lines and the dependency on Fluidd, and the user logs in twice.

*Security:* same as A, with a second refresh token in the browser.

### C. The server obtains access and hands it to the page

*Security:* **this removes the login.** The configurator's API cannot tell visitors apart, so everyone who can open `/configure` would get full control of the printer, including G-code.

It also fails technically as described: a one-shot token fetched by the server belongs to 127.0.0.1 and was refused for a browser at another address [run]. Working around that means giving out the API key or forging the client address. Do not build this.

### The server's own calls, needed with A or B

| Option | Assessment |
|---|---|
| Unix socket `~/printer_data/comms/moonraker.sock` | **Recommended.** No credential needed even under forced logins [run, both versions]. File permissions protect it, and the configurator runs as the same user (`src/scripts/service-template.service`). [Documented](https://moonraker.readthedocs.io/en/latest/external_api/introduction/#unix-socket-connection). |
| API key | Works [run], but the key must be read, stored and updated when it is regenerated, and fails with `enable_api_key: False`. |
| Forward the browser's token | Good for user actions, but the configurator also restarts Klipper at start-up, when there is no user (`src/instrumentation.ts:54`). |

*Security:* this gives the unauthenticated configurator API back some actions that Moonraker refuses today: restarting or stopping Klipper, and the console history in the debug zip. That is a small addition to what the API already allows, but it is a real one.

### The configurator's own API

Every procedure is a `publicProcedure`; there is no middleware or session (`src/server/trpc.ts`, `src/pages/api/trpc/`). Anyone who reaches port 80 can, without a login [read]:

- write the printer configuration and flash boards (`printer.saveConfiguration`, `mcu.flash*`);
- reboot the host, change Wi-Fi or stop the configurator (`reboot`, `wifi.*`, `kill`). `kill` is a plain GET, so any website open in a browser on the same network could trigger it;
- download the debug zip, which contains all `.cfg` and `.conf` files **including any password written in them**, and the logs.

So Moonraker's login protects Moonraker, not the machine. Step 3 closes this: the page sends its access token, and a tRPC middleware checks it by asking Moonraker's `/access/user`. With `force_logins` off the same check passes for trusted clients only if the visitor's real address is forwarded, so that case needs care.

## Recommended change

A for the browser plus the Unix socket for the server, in three steps that can be separate pull requests. The counts are estimates of added or changed lines.

### Step 1: browser (about 350 lines)

| File | Change | Lines |
|---|---|---|
| `src/moonraker/auth.ts` (new) | find, check and refresh the token; own login; `authFetch`; one-shot token | 120 |
| `src/components/moonraker-auth-provider.tsx` (new) | the one place that identifies on each connection; login form; reacts to logout | 130 |
| `src/app/template.tsx` | wrap `SyncWithMoonraker` in the provider | 5 |
| `src/moonraker/hooks.tsx` | "ready" means authorized, not just open | 35 |
| `src/moonraker/types.ts` | types for the `access.*` calls | 10 |
| `src/moonraker/migrations.ts` | `authFetch`; treat only 404 as "no version yet" | 25 |
| `src/app/analysis/hooks.tsx` | new one-shot token before each start of the worker | 20 |
| `src/app/analysis/analysis.tsx`, `src/components/moonraker-state-badge.tsx` | `authFetch`; "Login required" state | 8 |
| `src/package.json` | a small md5 package; browsers have no built-in md5 | 1 |

Three details decide whether this works:

- **Identify once.** All `useMoonraker` calls share one socket (`share: true`), and a second `identify` fails. Only the provider may do it, again after every reconnect.
- **Get the one-shot token from port 7125, not through nginx**, or it stops working with current Moonraker.
- **Block the page until authorized.** Otherwise it loads empty defaults and the user may save them.

### Step 2: server (about 130 lines)

| File | Change | Lines |
|---|---|---|
| `src/server/helpers/moonraker-client.ts` (new) | JSON-RPC over the Unix socket, HTTP if the socket is missing; errors are errors | 90 |
| `src/server/helpers/klipper.ts` | use it; report refusals; keep "unauthorized" apart from `error` | 25 |
| `src/server/routers/mcu.ts`, `src/pages/api/debug-zip.ts` | use it; stop when Klipper could not be stopped | 15 |

### Step 3: protect the configurator's API (about 120 lines)

`src/server/trpc.ts`, `src/pages/api/trpc/`, `src/utils/trpc.ts`, the file routes in `src/pages/api/`, and an exception for the `ratos` command line tool, which calls the same API from localhost (`src/cli/commands.tsx`).

Add about 200 lines of tests. No change to nginx, Moonraker or Fluidd is needed.

## Implementation

Two branches of the configurator, both from `v2.1.x-development` (`9a820c03`), not pushed:

| Branch | Contains | Worktree | PR text |
|---|---|---|---|
| `feat/moonraker-login` | steps 1 and 2 | `upstream/login/1` | [login-1.md](upstream-prs/login-1.md) |
| `feat/configurator-api-login` | step 3, on top of the first | `upstream/login/2` | [login-2.md](upstream-prs/login-2.md) |

### Where steps 1 and 2 differ from the plan above

- **How the page knows that a login is needed:** it sends `server.info` on the websocket and looks for "Unauthorized". `/access/info` can't be used for this: with `force_logins: False` it answers `login_required: false` to an address that Moonraker then refuses. A time-out or any other error counts as "no login needed", so the page behaves as before.
- **The form can appear with `force_logins: False`,** but only for an address outside `trusted_clients`. The configurator didn't work there before.
- **A login made in the configurator's form** is kept as a refresh token in `sessionStorage` and is gone when the tab is closed. There is no logout button.
- **After a logout elsewhere the page reloads.** `react-use-websocket` doesn't let a shared socket be closed, and a connection can identify only once.
- **`moonraker-state-badge.tsx` and `types.ts` are unchanged.** The form says what is wrong.
- **`md5` is a new dependency,** because Fluidd's keys contain the md5 of the printer's address. It was already installed for `copy-files-from-to`.

### Facts found on the way [run, both versions unless noted]

- On the websocket, a missing login is error `-32602` with the text "Unauthorized", and an unknown key is `-32601`. The code alone is not enough.
- A token of a logged-out session gets `400 Invalid key ID` on the websocket, and over HTTP `401` from pinned and `400` from current Moonraker. After a failed `identify` the same connection accepts a valid one.
- A wrong password is always HTTP 400. Only pinned Moonraker says "Invalid Password"; current Moonraker says "Bad Request".

### Design of step 3

**What is checked.** Every route under `/configure/api` that reads or changes something private goes through one function before its handler runs. For tRPC that is the whole router, so a new procedure is protected without anyone thinking of it.

| Route | Login needed |
|---|---|
| `trpc/*` (all procedures, `kill`, `reboot` and `clientLog` too) | yes |
| `debug-zip`, `download-firmware`, `update-logs/*` | yes |
| `printer-image`, `mcu-image`, `dfu-image` | no: pictures from the public RatOS repository, loaded by `<img>`, which can't send a login |
| the pages themselves | no: they contain no settings, and the login form is on them |

**When a login is needed.** Only if Moonraker says so: `access.info` over the Unix socket returns `login_required: true` when `force_logins` is on and a user exists. The answer is kept for 10 seconds. With `force_logins` off, nothing is checked and nothing changes.

**If Moonraker can't be asked** (it is stopped, or still starting), the last answer counts. "Login needed" is remembered as an empty file in `RATOS_DATA_DIR`. Otherwise the API would be open whenever Moonraker is down. Without that file the API stays open, as today. Consequence: with `force_logins` on and Moonraker down, the debug zip can't be downloaded in the browser; SSH still works.

**Who is let in.**

1. A request with a Moonraker access token in the `Authorization` header. The server asks Moonraker (`GET /access/user`) whether it is valid, and keeps a positive answer for 10 seconds. So a logout takes effect within 10 seconds.
2. A program on the printer itself: the connection comes from a loopback address and no proxy header names another client. nginx in RatOS always sets `X-Real-IP`, so nothing that came through nginx passes as local, not even a browser on the printer. This keeps the `ratos` command line tool, the update scripts that use it, and the `curl …/kill` of the image build working without changes. A connection to port 3000 from the network doesn't come from a loopback address, whatever its headers say.

Everybody else gets a plain 401.

This relies on nginx setting `X-Real-IP`, as the configuration of RatOS does. Another proxy on the printer that names the client in neither `X-Real-IP` nor `X-Forwarded-For` would make its visitors look like local programs.

**Pages rendered on the server.** Next.js also renders the pages on the printer, and calls the API from there without knowing the visitor. These calls carry a header that keeps them from passing as a local program. With a login needed they are refused, and the browser repeats them with the login.

**The page.** All calls go through one `fetch` that adds the token if Moonraker asked for a login. After a 401 it waits until Moonraker has accepted a login and repeats the request; the login form is open in the meantime. The debug zip's file list in the side menu now loads inside its own `Suspense`, when its window is opened. It used to hold up the frame of the page, and with it the login form. Downloads can't carry a header, so with a login they are fetched and then saved; without one the links work as before. A cookie would have been simpler, but other websites could then use it.

**The plain GET `kill`.** With a login needed it is refused like everything else. With `force_logins` off it stays as it is: the image build calls it with GET, and changing it would change behaviour for everybody. See the open questions.

### Building the web app

RatOS's own workflow (`.github/workflows/publish-v2.1.x.yml`) runs these in `src/`, then removes the sources and renames `src` to `app`:

```bash
pnpm install --frozen-lockfile
pnpm build
pnpm build:cli
```

- `pnpm install` is needed even over an existing installation: `md5` and `@types/md5` are new. The lockfile is updated.
- `pnpm build` writes `src/build`. `pnpm build:cli` writes `src/bin/*.mjs`, the `ratos` command line tool. Neither is in git.
- There must be no `src/.env.local` during the build, and `NEXT_PUBLIC_KLIPPER_HOSTNAME` must be empty. Otherwise the page connects to that host instead of the printer it was opened from.
- I ran the same steps by hand (`npx copy-files-from-to …`, `npx next build`, `npx tsx ./build.ts` in `src/cli`) in a `node:20-bookworm` container, not through the workflow.

### Results of 2026-12-28

Unit tests: 1614 passed before, 1673 with the first branch, 1705 with both. One test fails in all three, because it compiles firmware and the container has no Klipper.

The production build ran behind the nginx configuration of the RatOS image, next to Fluidd 1.39.0, with a stand-in for Klipper, on both Moonraker versions. Answers of the API with both branches, the same on both versions:

| Request | `force_logins: True` | `force_logins: False` |
|---|---|---|
| through nginx, no login: tRPC query, mutation, `debug-zip`, `update-logs/download` | 401 | 200 |
| through nginx, no login: `kill` (sent as OPTIONS, so as not to stop the server), `download-firmware` without a board | 401 | 405 |
| through nginx, invalid token, or `X-Real-IP: 127.0.0.1` sent by the client | 401 | 200 |
| through nginx, with a login | 200 | 200 |
| the same token 11 seconds after a logout | 401 | 200 |
| pictures, and the page itself | 200 | 200 |
| straight to port 3000 from the same machine, no login | 200 | 200 |
| `ratos extensions list`, `extensions symlink moonraker`, `config regenerate` | work | work |

With `force_logins: True` on current Moonraker only:

- straight to port 3000 from another address: 401, also with forged `X-Forwarded-For` or `X-Real-IP`;
- a local `GET …/kill` still stops the configurator;
- Moonraker stopped, also after a restart of the configurator: 401 through nginx, 200 for a local program.

In Chrome: the form on the wizard, analysis and update log pages; the refused requests continue after the login; the debug zip and its file list; a logout brings the form back; a token that expired while the page was open (pinned Moonraker). The saved settings were unchanged each time, and no token was in the configurator's log. With `force_logins: False` there is no form and nothing in the browser's storage. The one difference in requests is the file list of the debug zip: the stock page loads it on every page load, the new one when it is needed.

## How to test

1. **Unit tests** for the token lookup: active instance, `:7125` instance, other printer's instance, expired token, broken JSON. For migrations: a 401 must change nothing.
2. **Moonraker matrix.** `build/moonraker-auth/` (not in git) has the scripts: `start.sh`, `matrix.py`, `expiry.py`, `uds.py`, the nginx files and the stand-in page in `proto/`. Run against both versions, with `force_logins` on and off.
3. **In a browser,** configurator next to Fluidd: logged in to Fluidd; not logged in; log out in Fluidd while the configurator is open; leave it open for over an hour, then restart Moonraker; two users.
4. **Without logins:** the stock RatOS settings must behave as before, with no form.
5. **On the printer, idle:** open the configurator and compare its settings with the saved ones *before* saving anything; then VAOC movement; then a Realtime Analysis stream; then a board version check.

## Risks

- **A partial fix can erase the configurator's saved settings.** `getCurrentVersion` treats any failed answer as version 0 (`migrations.ts:183-193`). Migration 1 then deletes every key it cannot parse as JSON text, which is all of them once migrated (lines 29-60). Running the real `migrations.ts` with only its first request unauthenticated deleted all four test settings [run]. An expired token at the wrong moment would do exactly this, so the migration change belongs in the first commit. Take a database backup before testing on the printer.
- Fluidd may change its storage names. The form covers that.
- `clientLog` sends browser log entries to the server. Tokens and token URLs must never be logged.
- A user who sets no `cors_domains` still cannot use Realtime Analysis. The page should say so instead of showing a generic error.

## Workaround available today

There is no safe one that keeps `force_logins: True`. The way that works is to turn it off and trust one computer, preferably only while calibrating:

```ini
[authorization]
force_logins: False
trusted_clients:
  127.0.0.1
  <address of your computer>
```

Keep the existing `cors_domains`. If you open the configurator by IP address, add `http://<printer address>` there. Restart Moonraker while the printer is idle, and undo the change afterwards.

What this exposes:

- Anyone using that computer or that address controls the printer without a login. Other addresses still need one.
- **With the Moonraker version RatOS pins, the login no longer protects against anyone who can reach port 7125.** That version believes an `X-Real-IP: 127.0.0.1` header from any sender. An untrusted client got in this way with `force_logins: False`; with `True` it did not [run]. Current Moonraker refuses it [run]; the changelog lists the fix in 0.11.0. Block port 7125 in a firewall for everyone except that computer, or keep the window short.

Do not make nginx add the API key to requests. That gives every visitor full access.

## Existing work

None found. On 2026-12-27 searches of issues and pull requests across the Rat-OS organisation for `force_logins`, `trusted_clients`, `authorization moonraker`, `access_token` and `klippysocket`, plus the configurator's branch list, showed nothing about logins. A code search found `access_token` only in the configurator's type file: `src/moonraker/types.ts:193` already describes the `identify` parameter, but nothing uses it. [Rat-OS/RatOS#106](https://github.com/Rat-OS/RatOS/issues/106) is about websocket reconnects and is not related.

## Open questions

Decided on 2026-12-28: all three steps go to the printer in one upgrade. Upstream gets two pull requests. The second is offered as an improvement, not reported as a security hole: RatOS assumes a trusted local network without logins, and Mainsail, its default interface, has no login (owner, 2026-12-28).

For the owner:

1. Are Fluidd and the configurator opened under the same name? If one is opened by IP address and the other by name, the login is not shared and the form appears.
2. Should there be a logout button? A login made in the configurator's form ends with the tab. A login from Fluidd ends in Fluidd.

For the maintainers. In each case the code takes the choice that changes nothing with `force_logins` off:

3. With `force_logins` off the API stays open to everyone who can reach the printer, also to addresses that Moonraker itself refuses because they aren't in `trusted_clients`. Should the API follow `trusted_clients` too?
4. `kill` is a GET. With `force_logins` off, any website open in a browser on the same network can stop the configurator with a link or a picture. Making it a mutation needs a change in the image build.
5. With `force_logins` on and Moonraker down, the debug zip can't be downloaded in the browser. That is when it may be needed most. Is SSH enough?

Known limits:

- An accelerometer stream that is already open keeps running after a logout. Moonraker doesn't close it.
- One-shot tokens appear in `moonraker.log`, in the address of the stream. They work once and for 5 seconds.
- Current Moonraker can restrict host names with `allowed_hosts`. If that is set, it must contain `localhost`; otherwise the check of a login fails and the API refuses everyone from the network.

Not verified: anything on the printer itself, a real accelerometer, downloading compiled firmware, flashing a board through the protected API, how the form looks (Chrome gave no screenshots here; it was checked through the page's elements), and `pnpm install` of the new package on a printer.
