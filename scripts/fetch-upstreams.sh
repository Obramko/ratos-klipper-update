#!/usr/bin/env bash
# Clone the upstream repositories and check out the reference ("old") stack.
# Nothing from upstream is executed here.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
mkdir -p "$UPSTREAM" "$BUILD"

ensure_clone "$UPSTREAM/klipper" "$KLIPPER_URL"
ensure_commit "$UPSTREAM/klipper" "$KLIPPER_URL" "refs/tags/$KLIPPER_TAG:refs/tags/$KLIPPER_TAG" "$KLIPPER_COMMIT"
[ "$(git -C "$UPSTREAM/klipper" rev-parse "$KLIPPER_TAG^{commit}")" = "$KLIPPER_COMMIT" ] ||
	die "tag $KLIPPER_TAG does not point at $KLIPPER_COMMIT"
ensure_commit "$UPSTREAM/klipper" "$RATOS_KLIPPER_URL" "$RATOS_KLIPPER_BRANCH" "$RATOS_KLIPPER_COMMIT"

# The configurator is large, mostly board firmware and images: no blobs up front.
ensure_clone "$UPSTREAM/ratos-configurator" "$CONFIGURATOR_URL" --filter=blob:none --no-checkout
ensure_commit "$UPSTREAM/ratos-configurator" "$CONFIGURATOR_URL" "$CONFIGURATOR_BRANCH" "$CONFIGURATOR_COMMIT"
ensure_commit "$UPSTREAM/ratos-configurator" "$CONFIGURATOR_URL" "$CONFIGURATOR_SOURCE_BRANCH" "$CONFIGURATOR_SOURCE_COMMIT"

ensure_clone "$UPSTREAM/beacon_klipper" "$BEACON_URL"
ensure_commit "$UPSTREAM/beacon_klipper" "$BEACON_URL" master "$BEACON_COMMIT"
ensure_commit "$UPSTREAM/beacon_klipper" "$BEACON_URL" master "$BEACON_NEWEST_COMMIT"
ensure_clone "$UPSTREAM/klipper-phase-correction" "$PHASE_CORRECTION_URL"
ensure_commit "$UPSTREAM/klipper-phase-correction" "$PHASE_CORRECTION_URL" HEAD "$PHASE_CORRECTION_COMMIT"

# export_configuration <commit> <target>
# Only configuration/ matters to klippy. Skip firmware binaries and pictures.
export_configuration() {
	local commit="$1" target="$2"
	case "$target" in "$BUILD"/*) ;; *) die "refusing to replace $target" ;; esac
	rm -rf "$target"
	mkdir -p "$target"
	git -C "$UPSTREAM/ratos-configurator" ls-tree -r --name-only "$commit" configuration |
		grep -vE '\.(bin|uf2|hex|elf|png|jpg|jpeg|webp|gif|svg|pdf|mp4|stl)$' |
		xargs -d '\n' git -C "$UPSTREAM/ratos-configurator" archive "$commit" |
		tar -x -C "$target"
	printf '%s\n' "$commit" > "$target/COMMIT"
}

say "Checking out the reference stack in build/old"
fresh_tree "$UPSTREAM/klipper" "$RATOS_KLIPPER_COMMIT" "$BUILD/old/klipper"
export_configuration "$CONFIGURATOR_COMMIT" "$BUILD/old/configurator"
fresh_tree "$UPSTREAM/beacon_klipper" "$BEACON_COMMIT" "$BUILD/old/beacon"
link_modules "$BUILD/old"
say "Done"
