#!/usr/bin/env bash
# Build the ported ("new") stack for the offline tests in build/new:
# the Klipper fork, RatOS's modules with our patches, and Beacon.
# Usage: build-stack.sh [beacon commit]
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
"$ROOT/scripts/build-klipper-fork.sh" "$BUILD/new/klipper"
export_configuration "$CONFIGURATOR_COMMIT" "$BUILD/new/configurator"
for patch in "$ROOT"/configurator/patches/*.patch; do
	# The stack has only configuration/, some patches change src/ as well.
	# The ceiling keeps git from taking the folder for a part of this repository.
	grep -q '^+++ b/configuration/' "$patch" || continue
	GIT_CEILING_DIRECTORIES="$BUILD/new" git -C "$BUILD/new/configurator" apply --include='configuration/*' "$patch" ||
		die "$patch does not apply"
done
fresh_tree "$UPSTREAM/beacon_klipper" "${1:-$BEACON_COMMIT}" "$BUILD/new/beacon"
link_modules "$BUILD/new"
# Klippy compiles its C helper at the first start. The tests start many at
# once, and those would overwrite each other's file and hang.
for stack in old new; do
	(cd "$BUILD/$stack/klipper/klippy" &&
		"$ROOT/.venv/bin/python" -c "import chelper; chelper.get_ffi()")
done
say "New stack ready in build/new"
