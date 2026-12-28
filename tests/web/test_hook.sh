#!/usr/bin/env bash
# Update a printer to the web build with RatOS's real scripts and check that
# the web app starts afterwards. Usage: test_hook.sh [tree]
#   pull     from the version published now: "git pull" as Moonraker runs it,
#            with RatOS's post-merge hook
#   upgrade  from RatOS's own version: the commands of UPGRADE.md, steps 1 and 4
#   rollback the same, and then back with the commands of ROLLBACK.md, steps 2
#            and 3, without "ratos frontend"
# Each with pnpm 9 and with pnpm 12, which RatOS's hook installs. Needs the
# network for npm and Python packages. GitHub, systemd and Moonraker are
# replaced or missing. UPGRADE=<file> tries another version of UPGRADE.md, and ROLLBACK=<file>,
# CASES="pull-9 ..." runs only some cases. Output: build/web/hook-<case>.log
source "$(dirname "${BASH_SOURCE[0]}")/../../scripts/lib.sh"

if [ "${INSIDE:-}" != 1 ]; then
	tree="$(cd "${1:-$BUILD/web/fork}" && pwd)"
	new="$(git -C "$tree" rev-parse "$CONFIGURATOR_FORK_BRANCH")"
	upstream="$(realpath "$UPSTREAM")"
	ratos_image > /dev/null
	docker build -q -t ratos-klipper-update-web "$ROOT/tests/web" > /dev/null || die "cannot build the image"
	mkdir -p "$BUILD/web/home/pnpm-store" "$BUILD/web/home/pip-cache"
	failed=0
	for case in ${CASES:-pull-9 pull-12 upgrade-9 upgrade-12 rollback-9 rollback-12}; do
		# Without the CPUs' and the USB devices' folders in /sys the scripts
		# leave this computer's hardware alone
		docker run --rm --init --user root --tmpfs /sys/devices/system/cpu --tmpfs /sys/bus/usb \
			-v "$ROOT/tests:$ROOT/tests:ro" -v "$ROOT/scripts:$ROOT/scripts:ro" -v "$ROOT/fork.conf:$ROOT/fork.conf:ro" \
			-v "${UPGRADE:-$ROOT/UPGRADE.md}:$ROOT/UPGRADE.md:ro" -v "${ROLLBACK:-$ROOT/ROLLBACK.md}:$ROOT/ROLLBACK.md:ro" -v "$upstream:$upstream:ro" -v "$tree/.git:$tree/.git:ro" \
			-v "$BUILD/fork/klipper/.git:$BUILD/fork/klipper/.git:ro" \
			-v "$BUILD/web/home/pnpm-store:/store" -v "$BUILD/web/home/pip-cache:/pip-cache" \
			-e INSIDE=1 -e CASE="$case" -e TREE="$tree" -e NEW="$new" -e UPSTREAM_DIR="$upstream" \
			ratos-klipper-update-web bash ${TRACE:+-x} "$ROOT/tests/web/test_hook.sh" > "$BUILD/web/hook-$case.log" 2>&1 || failed=1
		echo "== $case"
		grep -E '^(ok  |FAILED|ERROR)' "$BUILD/web/hook-$case.log" || { echo "FAILED  nothing was checked"; failed=1; }
	done
	[ "$failed" = 0 ] || die "see build/web/hook-*.log"
	say "Printers update to ${new::8} with RatOS's own scripts, and the web app starts"
	exit
fi

# ---- Inside the container, as root ----
set +e
export HOME=/root
HOOK=/home/pi/ratos-configurator/.git/hooks/post-merge
as_pi() { sudo -u pi -H "$@"; }
git config --system --add safe.directory '*'
git config --system user.name test
git config --system user.email test@invalid
as_pi tee /home/pi/.npmrc <<< "store-dir=/store" > /dev/null
echo 'pi ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/pi
mkdir -p /etc/udev/rules.d /etc/logrotate.d
touch /var/log/ratos-configurator.log && chown pi:pi /var/log/ratos-configurator.log

# GitHub. The scripts compare URLs as text, so only the transfer is redirected.
mkdir /github
bare() { # <name> <objects> <commit> <branch>
	git init -q --bare "/github/$1"
	printf '%s\n' "$2/objects" "$UPSTREAM_DIR/${5:-klipper}/.git/objects" > "/github/$1/objects/info/alternates"
	git -C "/github/$1" update-ref "refs/heads/$4" "$3"
}
bare official "$UPSTREAM_DIR/klipper/.git" "$KLIPPER_COMMIT" master
bare ratos "$UPSTREAM_DIR/klipper/.git" "$RATOS_KLIPPER_COMMIT" "$RATOS_KLIPPER_BRANCH"
bare fork "$BUILD/fork/klipper/.git" "$(git -C "$BUILD/fork/klipper" rev-parse HEAD)" "$KLIPPER_FORK_BRANCH"
for repository in official fork; do
	git -C "/github/$repository" update-ref "refs/tags/$KLIPPER_TAG" "$(git -C "$UPSTREAM_DIR/klipper" rev-parse "$KLIPPER_TAG")"
done
bare configurator "$TREE/.git" "$CONFIGURATOR_FORK_PUBLISHED_COMMIT" "$CONFIGURATOR_FORK_BRANCH" ratos-configurator
bare stock-configurator "$TREE/.git" "$CONFIGURATOR_COMMIT" "$CONFIGURATOR_BRANCH" ratos-configurator
cat > /usr/local/bin/git <<END
#!/bin/bash
case " \$* " in *" fetch "*|*" pull "*)
	set -- -c "url./github/official.insteadOf=$KLIPPER_URL" -c "url./github/ratos.insteadOf=$RATOS_KLIPPER_URL" \\
		-c "url./github/fork.insteadOf=$KLIPPER_FORK_URL" -c "url./github/configurator.insteadOf=$CONFIGURATOR_FORK_URL" \\
		-c "url./github/stock-configurator.insteadOf=$CONFIGURATOR_URL" "\$@" ;;
esac
exec /usr/bin/git "\$@"
END

# systemd: only the configurator's service is real, see service-template.service
cat > /usr/local/bin/systemctl <<'END'
#!/bin/bash
echo "systemctl $*" >> /var/log/systemctl.log
case "$*" in
	*ratos-configurator*) ;;
	*) exit 0 ;;
esac
case "$1" in restart|stop)
	[ ! -e /run/configurator ] || kill -- "-$(cat /run/configurator)" 2>/dev/null
	sleep 1 ;;
esac
case "$1" in restart|start)
	cd /home/pi/ratos-configurator/app
	setsid sudo -u pi -H pnpm start >> /var/log/ratos-configurator.log 2>&1 < /dev/null &
	echo $! > /run/configurator ;;
esac
exit 0
END
ln -s systemctl /usr/local/bin/service
chmod +x /usr/local/bin/{git,systemctl}

# The printer as it is before the update
clone() { # <dir> <objects> <branch> <commit> <origin>
	as_pi /usr/bin/git init -q "/home/pi/$1"
	printf '%s\n' $2 > "/home/pi/$1/.git/objects/info/alternates"
	as_pi git -C "/home/pi/$1" remote add origin "$5"
	as_pi git -C "/home/pi/$1" config core.sparseCheckout true
	printf '%s\n' '/*' '!*.bin' '!*.uf2' '!*.hex' '!*.elf' > "/home/pi/$1/.git/info/sparse-checkout"
	as_pi git -C "/home/pi/$1" checkout -q -b "$3" "$4"
	as_pi git -C "/home/pi/$1" update-ref "refs/remotes/origin/$3" "$4"
	as_pi git -C "/home/pi/$1" config "branch.$3.remote" origin
	as_pi git -C "/home/pi/$1" config "branch.$3.merge" "refs/heads/$3"
}
configurator_objects="$TREE/.git/objects $UPSTREAM_DIR/ratos-configurator/.git/objects"
klipper_objects="$BUILD/fork/klipper/.git/objects $UPSTREAM_DIR/klipper/.git/objects"
if [ "${CASE%-*}" = pull ]; then
	clone ratos-configurator "$configurator_objects" "$CONFIGURATOR_FORK_BRANCH" "$CONFIGURATOR_FORK_PUBLISHED_COMMIT" "$CONFIGURATOR_FORK_URL"
	clone klipper "$klipper_objects" "$KLIPPER_FORK_BRANCH" "$(git -C /github/fork rev-parse "$KLIPPER_FORK_BRANCH")" "$KLIPPER_FORK_URL"
else
	clone ratos-configurator "$configurator_objects" "$CONFIGURATOR_BRANCH" "$CONFIGURATOR_COMMIT" "$CONFIGURATOR_URL"
	clone klipper "$klipper_objects" "$RATOS_KLIPPER_BRANCH" "$RATOS_KLIPPER_COMMIT" "$KLIPPER_URL"
	as_pi git -C /home/pi/klipper remote add ratos-fork "$RATOS_KLIPPER_URL"
fi
clone moonraker "$UPSTREAM_DIR/moonraker/.git/objects" master "$(git -C "$UPSTREAM_DIR/moonraker" rev-parse HEAD)" https://github.com/Arksine/moonraker.git
clone beacon "$UPSTREAM_DIR/beacon_klipper/.git/objects" master "$BEACON_COMMIT" "$BEACON_URL"
as_pi mkdir -p /home/pi/printer_data/{config,logs,ratos} /home/pi/klipper_linear_movement_analysis /home/pi/moonraker-timelapse/component
as_pi touch /home/pi/klipper_linear_movement_analysis/linear_movement_vibrations.py \
	/home/pi/moonraker-timelapse/component/timelapse.py /home/pi/printer_data/moonraker.asvc /home/pi/printer_data/config/moonraker.conf
as_pi ln -s /home/pi/ratos-configurator/configuration /home/pi/printer_data/config/RatOS
as_pi ln -s /home/pi/beacon/beacon.py /home/pi/klipper/klippy/extras/beacon.py
as_pi ln -s /home/pi/ratos-configurator/app/scripts/post-merge.sh "$HOOK"
ln -s /home/pi/ratos-configurator/app/bin/ratos /usr/local/bin/ratos
as_pi mkdir -p /home/pi/.config/pip /home/pi/.cache
as_pi tee /home/pi/.config/pip/pip.conf <<< $'[global]\ncache-dir = /pip-cache' > /dev/null
as_pi python3 -m venv /home/pi/klippy-env

failed=0
check() { # <what> <command...>
	local what="$1"; shift
	if "$@" > /tmp/check 2>&1; then echo "ok      $what"; else
		echo "FAILED  $what"; tail -n 15 /tmp/check | sed 's/^/        /'; failed=1
	fi
}
app_starts() {
	for _ in $(seq 40); do
		curl -sfo /dev/null http://127.0.0.1:3000/configure && break
		sleep 1
	done
	[[ "$(curl -sSf http://127.0.0.1:3000/configure/api/trpc/printer.printers)" == *"V-Core 4 IDEX"* ]] ||
		{ tail -n 12 /var/log/ratos-configurator.log; return 1; }
}
(cd /home/pi/ratos-configurator/app && as_pi pnpm install --frozen-lockfile --aggregate-output --no-color)
systemctl start ratos-configurator
check "before: the web app of the old version runs" app_starts
npm install -g "pnpm@${CASE#*-}"
echo "ok      before: pnpm $(pnpm --version)"

# Every command block of some steps of a guide, as the owner would paste them
follow() { # <guide> <step>...
	local guide="$1" step block; shift
	for step in "$@"; do
		awk -v step="^## $step\\\\." '/^## /{on=$0~step} on&&/^```$/{if(code)printf "%c",0; code=0} code; on&&/^```bash$/{code=1}' "$ROOT/$guide"
	done > /tmp/blocks
	[ -s /tmp/blocks ] || echo "FAILED  no commands found in $guide"
	while IFS= read -r -d '' block; do
		case "$block" in "ratos frontend"*) echo "(left out: $block)"; continue ;; esac
		echo "\$ $block"
		(cd /home/pi && as_pi bash -c "$block") < /dev/null 2>&1 || echo "FAILED  a command of $guide: ${block::100}"
		case "$block" in *"restart ratos-configurator"*) app_starts > /dev/null ;; esac
	done < /tmp/blocks
}
want="$NEW"
want_klipper="$(git -C /github/fork rev-parse "$KLIPPER_FORK_BRANCH")"

echo "---- The update"
git -C /github/configurator update-ref "refs/heads/$CONFIGURATOR_FORK_BRANCH" "$NEW"
if [ "${CASE%-*}" = pull ]; then
	(cd / && as_pi git -C /home/pi/ratos-configurator pull --ff-only) 2>&1 | tee /tmp/update
	# Moonraker restarts the managed services after an update
	systemctl restart ratos-configurator
else
	follow UPGRADE.md 1 | tee /tmp/update
	check "step 1 shows what the guide says" diff /dev/fd/3 <(grep -v '^\$\|^[[:space:]]*$' /tmp/update) 3<<< "$RATOS_KLIPPER_COMMIT
$CONFIGURATOR_COMMIT
$CONFIGURATOR_BRANCH"
	follow UPGRADE.md 4 | tee -a /tmp/update
fi
if [ "${CASE%-*}" = rollback ]; then
	check "the switch: the web app of the fork starts" app_starts
	npm install -g "pnpm@${CASE#*-}"
	echo "ok      before the way back: pnpm $(pnpm --version)"
	mv /tmp/update /tmp/update.there
	follow ROLLBACK.md 2 3 | tee /tmp/update
	! grep -q "^FAILED" /tmp/update.there || failed=1
	want="$CONFIGURATOR_COMMIT" want_klipper="$RATOS_KLIPPER_COMMIT"
fi
! grep -q "^FAILED" /tmp/update || failed=1

echo "---- After the update"
check "configurator ${want::8} is there, without changes" env WANT="$want" bash -c \
	'cd /home/pi/ratos-configurator && [ "$(git rev-parse HEAD)" = "$WANT" ] && ! git status --porcelain | grep .'
check "RatOS's script reports success" grep -q "RatOS update completed successfully" /tmp/update
check "pnpm $(cd / && pnpm --version) is one that works" bash -c '[[ "$(cd / && pnpm --version)" =~ ^(9|10)\. ]]'
check "Klipper is ${want_klipper::8}" bash -c "[ \"\$(git -C /home/pi/klipper rev-parse HEAD)\" = $want_klipper ]"
check "RatOS's modules are linked into Klipper" test -e /home/pi/klipper/klippy/extras/ratos.py
check "the web app starts" app_starts
check "ratos --help" bash -c 'sudo -u pi -H ratos --help | grep "RatOS CLI for interacting"'
[ "$want" != "$NEW" ] || check "ratos frontend --help offers the three versions of Fluidd" bash -c \
	'out="$(sudo -u pi -H ratos frontend --help)"; echo "$out"; for name in "fluidd " fluidd-vanilla fluidd-experimental mainsail; do grep -q "^  $name" <<< "$out" || exit 1; done'
exit "$failed"
