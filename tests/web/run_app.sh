#!/usr/bin/env bash
# Start a built configurator the way a printer does and check that it works.
# Usage: run_app.sh [git tree] [commit] (default: build/web/fork and its HEAD)
# Debian 11 with Node 18, on this computer's processor. Pictures of the pages:
# build/web/pages/.
source "$(dirname "${BASH_SOURCE[0]}")/../../scripts/lib.sh"
here="$ROOT/tests/web"
tree="$(cd "${1:-$BUILD/web/fork}" && pwd)"
commit="$(git -C "$tree" rev-parse "${2:-HEAD}^{commit}")"
home="$BUILD/web/printer"
name="ratos-web-test-$$"
browser=ratos-klipper-update-browser
ratos_image > /dev/null
docker build -q -t ratos-klipper-update-web "$here" > /dev/null || die "cannot build the image"
docker build -q -t "$browser" - > /dev/null <<'END' || die "cannot build the browser image"
FROM mcr.microsoft.com/playwright/python:v1.64.1-noble
RUN pip install --break-system-packages -q playwright==1.64.*
END

# The printer's clone has exactly what git has, nothing from the build
rm -rf "$home"
mkdir -p "$home"/{printer_data/{config,logs,ratos},moonraker,klipper/klippy/extras,klippy-env,pnpm-store} "$BUILD/web/pages"
git init -q "$home/ratos-configurator"
echo "$(realpath "$tree")/.git/objects
$(realpath "$UPSTREAM/ratos-configurator")/.git/objects" > "$home/ratos-configurator/.git/objects/info/alternates"
git -C "$home/ratos-configurator" sparse-checkout set --no-cone '/*' '!*.bin' '!*.uf2' '!*.hex' '!*.elf'
git -C "$home/ratos-configurator" checkout -q -b printer "$commit"
git -C "$home/klipper" init -q
git -C "$home/klipper" -c user.name=test -c user.email=noreply@invalid commit -q --allow-empty -m klipper
# The settings that the wizard saves for a V-Core 4 IDEX 400 with default hardware
python3 - "$home" <<'END'
import json, sys
home = sys.argv[1]
printer = json.load(open(home + "/ratos-configurator/configuration/printers/v-core-4-idex/printer-definition.json"))
defaults = printer["defaults"]
for toolhead in defaults["toolheads"]:
    toolhead.setdefault("xAccelerometer", "toolboard")
    toolhead.setdefault("yAccelerometer", "toolboard")
    toolhead.setdefault("thermistor", "PT1000")
settings = {"printer": "v-core-4-idex", "size": printer["sizes"]["400"],
            "controlboard": defaults.pop("board"), "controllerFan": defaults.get("controllerFan", "2pin"),
            "performanceMode": True, "standstillStealth": False, "stealthchop": False, **defaults}
json.dump(settings, open(home + "/printer_data/ratos/last-printer-settings.json", "w"))
END

trap 'docker rm -f "$name" > /dev/null 2>&1' EXIT
docker run -d --init --name "$name" --user "$(id -u):$(id -g)" -v "$home:/home/pi" \
	-v "$BUILD/web/home/pnpm-store:/store" -v "$(realpath "$UPSTREAM/ratos-configurator")/.git/objects:$(realpath "$UPSTREAM/ratos-configurator")/.git/objects:ro" \
	-v "$tree/.git/objects:$tree/.git/objects:ro" \
	-e HOME=/home/pi ratos-klipper-update-web bash -euc '
		cd /home/pi/ratos-configurator/app
		pnpm install --frozen-lockfile --aggregate-output --no-color --config.confirmModulesPurge=false --store-dir /store
		exec pnpm start' > /dev/null
inside() { docker exec "$name" bash -c "$1"; }

failed=0
check() { # <what> <command> <text that must be in the output>
	local out
	if out="$(eval "$2" 2>&1)" && grep -qF -- "$3" <<< "$out"; then
		printf 'ok      %s\n' "$1"
	else
		printf 'FAILED  %s\n%s\n' "$1" "$(tail -n 15 <<< "$out" | cut -c1-300)"; failed=1
	fi
}
api() { inside "curl -sSf 'http://127.0.0.1:3000/configure/api/trpc/$1'"; }

for _ in $(seq 90); do
	inside 'curl -sfo /dev/null http://127.0.0.1:3000/configure' 2>/dev/null && break
	[ "$(docker inspect -f '{{.State.Running}}' "$name")" = true ] || break
	sleep 2
done
check "the server answers" "inside 'curl -sS --fail http://127.0.0.1:3000/configure'" "/configure/_next/static/"
check "it knows its version" "api version" "$(git -C "$home/ratos-configurator" describe --tags --always)"
check "it reads the printers" "api printer.printers" "V-Core 4 IDEX"
check "it reads the boards" "api 'mcu.boards?input=%7B%22json%22%3A%7B%7D%7D'" "Octopus"
check "it generates the configuration" "diff <(cat '$home/printer_data/config/RatOS.cfg'; echo) '$ROOT/tests/config/v-core-4-idex-400/RatOS.cfg' && echo same" "same"
check "ratos --help" "inside '/home/pi/ratos-configurator/app/bin/ratos --help'" "RatOS CLI for interacting"
check "ratos info" "inside '/home/pi/ratos-configurator/app/bin/ratos info'" "Klipper Version"
check "ratos extensions list" "inside '/home/pi/ratos-configurator/app/bin/ratos extensions list'" ""
check "ratos frontend --help" "inside '/home/pi/ratos-configurator/app/bin/ratos frontend --help'" "fluidd-vanilla"
check "no changes in git" "inside 'cd ~/ratos-configurator && git status --porcelain | wc -l'" "0"
docker run --rm --network "container:$name" -v "$here:/test:ro" -v "$BUILD/web/pages:/pages" \
	--user "$(id -u):$(id -g)" -e HOME=/tmp "$browser" python3 /test/pages.py /pages || failed=1
docker logs "$name" > "$BUILD/web/server.log" 2>&1
echo "Errors in the server's log:"
cat "$BUILD/web/server.log" "$home/printer_data/logs/ratos-configurator.log" 2>/dev/null |
	grep -oE '"level":(50|60).*|[A-Za-z]*Error:.*' | grep -oE '"msg":"[^"]*|^[A-Za-z]*Error:.*' |
	grep -v "^Error: Key '" | cut -c1-200 | sort | uniq -c || true
[ "$failed" = 0 ] && say "The configurator starts and works ($commit)" || die "some checks failed, see build/web/server.log"
