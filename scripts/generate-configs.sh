#!/usr/bin/env bash
# Render RatOS's default configuration for every V-Core 4 and 4.1 model and
# size into tests/config/, using RatOS's own templates. Needs docker.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
tree="$BUILD/configurator-src"
"$ROOT/scripts/export-configurator-src.sh" "$CONFIGURATOR_SOURCE_COMMIT" "$tree"
cp "$ROOT/tests/config-generator/generate.test.ts" "$tree/src/__tests__/zz-generate.test.ts"
rm -rf "$BUILD/generated"
"$ROOT/scripts/configurator-container.sh" "$tree" npx vitest run zz-generate
for dir in "$BUILD"/generated/*/; do
	target="$ROOT/tests/config/$(basename "$dir")"
	rm -rf "$target"
	cp -r "$dir" "$target"
	rm -f "$target/crowsnest.conf"
	# Paths of the container become the ones on a printer
	grep -rl /tmp/config "$target" | xargs -r sed -i 's|/tmp/config|/home/pi/printer_data/config|g'
	# A freshly installed printer has no Beacon model yet, and cannot home Z
	# without one, so add the result of a calibration.
	cat "$ROOT/tests/config-generator/calibration.cfg" >> "$target/printer.cfg"
done

# The template always writes safe_distance 55. RatOS's size files say 70 and
# 61.85, so test these too.
variant() {
	local target="$ROOT/tests/config/$1-safe$2"
	rm -rf "$target"
	cp -r "$ROOT/tests/config/$1" "$target"
	sed -i "s/^safe_distance: 55/safe_distance: $2/" "$target/printer.cfg"
}
variant v-core-4-idex-500 70
variant v-core-4-1-idex-500 61.85
