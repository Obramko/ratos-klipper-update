#!/usr/bin/env bash
# Build the MCU data dictionaries for both Klipper versions, using the firmware
# settings RatOS ships for each board. The compilers are those of Debian 11, as
# on the printer, so this also proves that the printer can build its firmware.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
image="$(ratos_image)"

OUT="$BUILD/dict"
WORK="$BUILD/firmware"
BOARDS=(btt-octopus-11 btt-ebb42-12 ldo-orbitool-o2s host)

# build_one <old|new> <commit> <board>
build_one() {
	local version="$1" commit="$2" board="$3"
	local tree="$WORK/$version-$board" log="$WORK/$version-$board.log"
	fresh_tree "$UPSTREAM/klipper" "$commit" "$tree"
	if [ "$board" = host ]; then
		echo "CONFIG_MACH_LINUX=y" > "$tree/.config"
	else
		git -C "$UPSTREAM/ratos-configurator" show \
			"$CONFIGURATOR_COMMIT:configuration/boards/$board/firmware.config" | tr -d '\r' > "$tree/.config"
	fi
	if ! docker run --rm --network none --user "$(id -u):$(id -g)" -v "$tree:/klipper" -w /klipper \
		"$image" sh -c 'make olddefconfig && make -j4' > "$log" 2>&1; then
		printf 'FAILED %s %s, see %s\n' "$version" "$board" "$log"
		tail -n 5 "$log"
		return 1
	fi
	mkdir -p "$OUT/$version"
	cp "$tree/out/klipper.dict" "$OUT/$version/$board.dict"
	printf 'built  %s %s %s\n' "$version" "$board" "$(grep -oE '^CONFIG_MCU="[^"]*"' "$tree/.config")"
}

rm -rf "$OUT" "$WORK"
mkdir -p "$OUT" "$WORK"
pids=()
for board in "${BOARDS[@]}"; do
	build_one old "$RATOS_KLIPPER_COMMIT" "$board" & pids+=($!)
	build_one new "$KLIPPER_COMMIT" "$board" & pids+=($!)
done
failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
[ "$failed" = 0 ] || exit 1
for version in old new; do
	python3 -I "$ROOT/tests/make_beacon_dict.py" "$OUT/$version/btt-ebb42-12.dict" "$OUT/$version/beacon.dict"
done
