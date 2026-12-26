#!/usr/bin/env bash
# Build the MCU data dictionaries for both Klipper versions, using the firmware
# settings RatOS ships for each board. This also proves the firmware compiles.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
command -v arm-none-eabi-gcc >/dev/null || die "arm-none-eabi-gcc is missing (see PLAN.md, section 8)"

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
	if ! { make -C "$tree" olddefconfig && make -C "$tree" -j4; } > "$log" 2>&1; then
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
