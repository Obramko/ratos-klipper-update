#!/usr/bin/env bash
# Compile and flash the owner's boards with the configurator's own server code
# and scripts, in a container with simulated boards.
# Usage: run.sh [new|old|stock]
#   new    Klipper v0.14.0 with our patches, boards start with the old firmware
#   old    the original stack, for comparison
#   stock  Klipper v0.14.0 with RatOS's own version check, which must fail
# BAIL=0 runs the other tests too after one has failed.
# Needs build/configurator-src (scripts/export-configurator-src.sh).
source "$(dirname "${BASH_SOURCE[0]}")/../../scripts/lib.sh"
mode="${1:-new}"

if [ "${INSIDE:-}" != 1 ]; then
	ratos_image >/dev/null
	docker build -q -t ratos-klipper-update-flash "$ROOT/tests/flash" >/dev/null || die "cannot build the image"
	script="$(mktemp -d)"
	trap 'rm -rf "$script"' EXIT
	# The boards' place in /sys: every pseudo terminal N is a USB device 1-1.N
	mkdir "$script/tty"
	for n in $(seq 0 60); do
		usb="devices/usb1/1-1.$n"
		mkdir -p "$script/tty/$usb/1-1.$n:1.0/tty/$n"
		ln -s ../../../1-1.$n:1.0 "$script/tty/$usb/1-1.$n:1.0/tty/$n/device"
		ln -s "$usb/1-1.$n:1.0/tty/$n" "$script/tty/$n"
		echo 0483 > "$script/tty/$usb/idVendor"
		echo df11 > "$script/tty/$usb/idProduct"
	done
	# The scripts and board files that our patches change, over RatOS's own
	mounts=()
	if [ "$mode" = new ]; then
		git init -q "$script/patched"
		mapfile -t files < <(sed -nE 's#^\+\+\+ b/((src/scripts|configuration/scripts|configuration/boards)/.*)#\1#p' \
			"$ROOT"/configurator/patches/*.patch | sort -u)
		for file in "${files[@]}"; do
			mkdir -p "$script/patched/$(dirname "$file")"
			GIT_NO_LAZY_FETCH=1 git -C "$UPSTREAM/ratos-configurator" show "$CONFIGURATOR_SOURCE_COMMIT:$file" > "$script/patched/$file"
			chmod --reference="$BUILD/configurator-src/$file" "$script/patched/$file"
			mounts+=(-v "$script/patched/$file:$BUILD/configurator-src/$file:ro")
		done
		for patch in "$ROOT"/configurator/patches/*.patch; do
			git -C "$script/patched" apply --include='src/scripts/*' --include='configuration/scripts/*' \
				--include='configuration/boards/*' "$patch"
		done
	fi
	docker run --rm --network none -v "$ROOT:$ROOT:ro" -v "$script/tty:/sys/class/tty:ro" \
		"${mounts[@]}" -e INSIDE=1 ${BAIL:+-e BAIL="$BAIL"} ratos-klipper-update-flash \
		bash ${TRACE:+-x} "$ROOT/tests/flash/run.sh" "$mode"
	exit
fi

# ---- Inside the container, as root ----
trap 'echo "FAILED: line $LINENO: $BASH_COMMAND"' ERR
echo "127.0.0.1 $(hostname)" >> /etc/hosts
git config --system --add safe.directory '*'
KLIPPER="$BUILD/new/klipper" COMMIT=HEAD
[ "$mode" != old ] || { KLIPPER="$UPSTREAM/klipper" COMMIT="$RATOS_KLIPPER_COMMIT"; }
as_pi() { sudo -u pi -H "$@"; }

# Firmware for the simulated boards. Real boards have a "reset" command.
simulated() {
	git clone -q --shared --no-checkout "$2" "/opt/firmware-$1"
	cd "/opt/firmware-$1"
	git checkout -q --detach "$3"
	printf 'void command_reset(uint32_t *args) { execv(orig_argv[0], orig_argv); }\nDECL_COMMAND_FLAGS(command_reset, HF_IN_SHUTDOWN, "reset");\n' >> src/linux/main.c
	echo CONFIG_MACH_LINUX=y > .config
	{ make olddefconfig && make -j4; } > /tmp/firmware.log 2>&1 || { tail /tmp/firmware.log; exit 1; }
}
simulated old "$UPSTREAM/klipper" "$RATOS_KLIPPER_COMMIT" &
simulated new "$BUILD/new/klipper" HEAD &

# /home/pi like on a printer
as_pi git clone -q --shared --no-checkout "$KLIPPER" /home/pi/klipper
as_pi git -C /home/pi/klipper checkout -q --detach "$COMMIT"
as_pi mkdir -p /home/pi/ratos-configurator/src /home/pi/printer_data/{config,ratos,logs}
ln -s "$BUILD/configurator-src/configuration" /home/pi/ratos-configurator/configuration
ln -s "$BUILD/configurator-src/configuration" /home/pi/printer_data/config/RatOS
(cd "$BUILD/configurator-src/src" && tar -c --exclude=./node_modules --exclude=./build --exclude=./__tests__ --exclude=./public .) |
	as_pi tar -x -C /home/pi/ratos-configurator/src
ln -s "$BUILD/configurator-src/src/node_modules" /home/pi/ratos-configurator/src/node_modules
as_pi mkdir -p /home/pi/ratos-configurator/src/__tests__
as_pi cp "$ROOT/tests/flash/flash.test.ts" /home/pi/ratos-configurator/src/__tests__/
as_pi cp "$ROOT/tests/flash/vitest.config.mts" /home/pi/ratos-configurator/src/flash.config.mts
as_pi touch /home/pi/ratos-configurator/src/empty.ts
as_pi rm -f /home/pi/ratos-configurator/src/.env.test
as_pi cp "$BUILD/configurator-src/src/__tests__/fixtures/idex-config.json" /home/pi/printer_data/ratos/last-printer-settings.json
ln -s "$ROOT/.venv" /home/pi/klippy-env
for name in hardware lsusb dfu-util service systemctl; do
	install -m 755 "$ROOT/tests/flash/hardware.py" "/usr/local/bin/$name"
done
echo 'pi ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/pi
wait
as_pi sh -c 'cd /home/pi/klipper/klippy && /home/pi/klippy-env/bin/python -c "import chelper; chelper.get_ffi()"' > /tmp/chelper.log 2>&1 || { cat /tmp/chelper.log; exit 1; }

# The boards as the previous RatOS left them
for serial in btt-octopus-11 btt-ebb42-12-t0 btt-ebb42-12-t1; do hardware plug "$serial" old; done
install /opt/firmware-old/out/klipper.elf /usr/local/bin/klipper_mcu
systemctl restart klipper_mcu
service klipper start

describe() { git -C "$1" describe --always --tags --long; }
cd /home/pi/ratos-configurator/src
status=0
as_pi env CI=1 FLASH_MODE="$mode" \
	START_VERSION="$(describe /opt/firmware-old)" TARGET_VERSION="$(describe /home/pi/klipper)" \
	USER=pi NODE_ENV=production RATOS_CONFIGURATION_PATH=/home/pi/ratos-configurator/configuration \
	RATOS_SCRIPT_DIR=/home/pi/ratos-configurator/src/scripts KLIPPER_CONFIG_PATH=/home/pi/printer_data/config \
	KLIPPER_DIR=/home/pi/klipper KLIPPER_ENV=/home/pi/klippy-env MOONRAKER_DIR=/home/pi/moonraker \
	LOG_FILE=/home/pi/printer_data/logs/ratos-configurator.log RATOS_DATA_DIR=/home/pi/printer_data/ratos \
	node node_modules/vitest/vitest.mjs run --config flash.config.mts ${BAIL:+--bail="$BAIL"} || status=1
echo "---- What reached the hardware"
cat /run/hardware.log
exit $status
