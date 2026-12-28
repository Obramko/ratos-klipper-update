#!/usr/bin/env bash
# Compile the firmware of every board the configurator offers, with the old
# and the new Klipper, in the Debian 11 container.
# Same steps as compileFirmware() in the configurator's src/server/routers/mcu.ts
# plus klipper-compile.sh: copy firmware.config, set the USB serial number,
# make olddefconfig, make clean, make, take out/klipper.<extension>.
# The new Klipper gets the board files with configurator/patches applied;
# STOCK=1 leaves them as RatOS has them.
# Usage: compile_boards.sh [board...]     Results: build/audit/boards/
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"
OUT="$BUILD/audit/boards"
WORK="$BUILD/audit/boards-work"
SOURCE="$UPSTREAM/ratos-configurator"
export GIT_NO_LAZY_FETCH=1
image="$(ratos_image)"
mkdir -p "$OUT" "$WORK"
[ -e "$BUILD/audit/klipper-new/.git" ] || "$ROOT/scripts/build-klipper-fork.sh" "$BUILD/audit/klipper-new"
new_commit="$(git -C "$BUILD/audit/klipper-new" rev-parse HEAD)"

# show <old|new> <file>
show() {
	if [ -e "$WORK/patched-$1/configuration/boards/$2" ]; then
		cat "$WORK/patched-$1/configuration/boards/$2"
	else
		git -C "$SOURCE" show "$CONFIGURATOR_COMMIT:configuration/boards/$2"
	fi
}
# Board files changed by our patches
rm -rf "$WORK/patched-new"
mkdir -p "$WORK/patched-new"
if [ "${STOCK:-}" != 1 ]; then
	git init -q "$WORK/patched-new"
	mapfile -t files < <(sed -n 's|^+++ b/\(configuration/boards/\)|\1|p' "$ROOT"/configurator/patches/*.patch | sort -u)
	for file in "${files[@]}"; do
		mkdir -p "$WORK/patched-new/$(dirname "$file")"
		git -C "$SOURCE" show "$CONFIGURATOR_COMMIT:$file" > "$WORK/patched-new/$file"
	done
	for patch in "$ROOT"/configurator/patches/*.patch; do
		! grep -q '^+++ b/configuration/boards/' "$patch" ||
			git -C "$WORK/patched-new" apply --include='configuration/boards/*' "$patch"
	done
fi

# build_one <old|new> <board>
build_one() {
	local version="$1" board="$2" tree="$WORK/$1-$2" result="$OUT/$1/$2" id binary extension toolboard host
	mkdir -p "$result"
	rm -f "$result"/*
	if [ "$version" = old ]; then
		fresh_tree "$UPSTREAM/klipper" "$RATOS_KLIPPER_COMMIT" "$tree"
	else
		fresh_tree "$BUILD/audit/klipper-new" "$new_commit" "$tree"
	fi
	IFS='|' read -r id binary toolboard host < <(show "$version" "$board/board-definition.json" | python3 -I -c '
import json, sys
b = json.load(sys.stdin)
print(b["id"], b["firmwareBinaryName"], b.get("isToolboard", ""), b.get("isHost", ""), sep="|")')
	extension=".${binary##*.}"
	case "$binary" in *.elf.hex) extension=.elf.hex ;; esac
	show "$version" "$board/firmware.config" > "$result/requested.config"
	if [ "$host" != True ]; then
		[ "$toolboard" = True ] && id="$id-t0"
		sed -i -E "s/CONFIG_USB_SERIAL_NUMBER=\".+\"/CONFIG_USB_SERIAL_NUMBER=\"$id\"/" "$result/requested.config"
	fi
	cp "$result/requested.config" "$tree/.config"
	docker run --rm --network none --user "$(id -u):$(id -g)" -v "$ROOT:$ROOT:ro" -v "$tree:/klipper" -w /klipper "$image" \
		sh -c 'make olddefconfig && make clean && make -j2' > "$result/log" 2>&1
	local status=$?
	cp "$tree/.config" "$result/final.config"
	if [ "$status" = 0 ] && [ -e "$tree/out/klipper$extension" ]; then
		cp "$tree/out/klipper$extension" "$result/"
		cp "$tree/out/klipper.dict" "$result/"
		echo ok > "$result/status"
	else
		echo "failed (exit $status, klipper$extension $([ -e "$tree/out/klipper$extension" ] && echo there || echo missing))" > "$result/status"
	fi
	rm -rf "$tree"
	printf '%-4s %-26s %s\n' "$version" "$board" "$(cat "$result/status")"
}
export -f build_one show fresh_tree die say
export ROOT OUT WORK SOURCE BUILD UPSTREAM CONFIGURATOR_COMMIT RATOS_KLIPPER_COMMIT new_commit image

boards=("$@")
[ $# -gt 0 ] || mapfile -t boards < <(git -C "$SOURCE" ls-tree -r --name-only "$CONFIGURATOR_COMMIT" configuration/boards |
	sed -n 's|^configuration/boards/\([^/]*\)/firmware\.config$|\1|p')
say "${#boards[@]} boards"
for board in "${boards[@]}"; do printf 'old %s\nnew %s\n' "$board" "$board"; done |
	xargs -P "${JOBS:-6}" -L 1 bash -c 'build_one "$@"' _
