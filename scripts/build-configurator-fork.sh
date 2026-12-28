#!/usr/bin/env bash
# Build the configurator branch for the printer: RatOS's own built branch plus
# configurator/patches. Usage: build-configurator-fork.sh [target]
# Needs build-klipper-fork.sh to have run (build/fork/klipper).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
target="$(realpath -m "${1:-$BUILD/fork/configurator}")"
case "$target" in "$BUILD"/*) ;; *) die "refusing to replace $target" ;; esac
source_clone="$UPSTREAM/ratos-configurator"
patches="$(mktemp -d)"
trap 'rm -rf "$patches"' EXIT

# RatOS's build moves src/ to app/. Its scripts are copied as they are, so
# they can be patched there; the web app itself is compiled and cannot.
for patch in "$ROOT"/configurator/patches/*.patch; do
	! grep '^+++ b/src/' "$patch" | grep -qv '^+++ b/src/scripts/' ||
		die "$patch changes the web app, which needs a build of its own"
	sed 's#\([ab]\)/src/scripts/#\1/app/scripts/#g' "$patch" > "$patches/$(basename "$patch")"
done

# RatOS builds the deployment branch from its source branch. Patching the
# built one is only right while both have the same version of these files.
mapfile -t files < <(sed -n 's|^+++ b/||p' "$patches"/*.patch | sort -u)
for file in "${files[@]}"; do
	[ "$(git -C "$source_clone" rev-parse "$CONFIGURATOR_SOURCE_COMMIT:${file/#app\//src/}")" = \
		"$(git -C "$source_clone" rev-parse "$CONFIGURATOR_COMMIT:$file")" ] ||
		die "$file differs between RatOS's source and deployment branches"
done

# Only the patched files are checked out: the rest is hundreds of megabytes
rm -rf "${target:?}"
mkdir -p "$(dirname "$target")"
git init -q "$target"
echo "$(realpath "$source_clone")/.git/objects" > "$target/.git/objects/info/alternates"
git -C "$target" remote add origin "$CONFIGURATOR_URL"
git -C "$target" config remote.origin.promisor true
git -C "$target" config remote.origin.partialclonefilter blob:none
git -C "$target" sparse-checkout set --no-cone "${files[@]/#//}"
git -C "$target" checkout -q -b "$CONFIGURATOR_FORK_BRANCH" "$CONFIGURATOR_COMMIT"
apply_patches "$target" "$patches"

changed="$(git -C "$target" diff --name-only "$CONFIGURATOR_COMMIT" HEAD | sort)"
[ "$changed" = "$(printf '%s\n' "${files[@]}")" ] || die "unexpected files changed: $changed"

# The update pipeline must point at the Klipper this repository builds
pinned="$(sed -n '/^\[update_manager klipper\]/,/^\[/s/^pinned_commit: *//p' "$target/configuration/moonraker.conf")"
klipper="$(git -C "$BUILD/fork/klipper" rev-parse HEAD)" || die "run build-klipper-fork.sh first"
[ "$pinned" = "$klipper" ] ||
	die "moonraker.conf pins Klipper $pinned, but build-klipper-fork.sh made $klipper"
grep -qF "\"$KLIPPER_FORK_URL\"" "$target/configuration/scripts/klipper-fork-migration.sh" &&
	grep -qF "TARGET_BRANCH=\"$KLIPPER_FORK_BRANCH\"" "$target/configuration/scripts/klipper-fork-migration.sh" ||
	die "klipper-fork-migration.sh does not match fork.conf"
say "Configurator fork: $(git -C "$target" rev-parse HEAD), ${#files[@]} files changed"
