# Shared helpers. Source this file; do not run it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="$ROOT/upstream"
BUILD="$ROOT/build"
# shellcheck source=../fork.conf
source "$ROOT/fork.conf"

say() { printf '==> %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# ensure_clone <dir> <url> [git clone options...]
ensure_clone() {
	local dir="$1" url="$2"
	shift 2
	[ -e "$dir/.git" ] || { say "Cloning $url"; git clone -q "$@" "$url" "$dir"; }
}

# ensure_commit <dir> <url> <ref> <commit>
# Fetch only when the commit is missing. The ref is a branch or tag that has it.
ensure_commit() {
	local dir="$1" url="$2" ref="$3" commit="$4"
	git -C "$dir" cat-file -e "$commit^{commit}" 2>/dev/null ||
		git -C "$dir" fetch -q "$url" "$ref"
	git -C "$dir" cat-file -e "$commit^{commit}" 2>/dev/null ||
		die "$commit not found in $url ($ref)"
}

# fresh_tree <source clone> <commit> <target>
# A disposable checkout. The object store is shared, so it is cheap.
fresh_tree() {
	local src="$1" commit="$2" target="$3"
	case "$target" in "$BUILD"/*) ;; *) die "refusing to replace $target" ;; esac
	rm -rf "$target"
	mkdir -p "$(dirname "$target")"
	git clone -q --shared --no-checkout "$src" "$target"
	git -C "$target" checkout -q --detach "$commit"
}

# link_modules <stack dir>
# Symlink RatOS's modules and Beacon into Klipper the way RatOS does it.
link_modules() {
	local stack="$1" f
	for f in "$stack"/configurator/configuration/klippy/*.py; do
		ln -sfn "$f" "$stack/klipper/klippy/extras/$(basename "$f")"
	done
	for f in "$stack"/configurator/configuration/klippy/kinematics/*.py; do
		ln -sfn "$f" "$stack/klipper/klippy/kinematics/$(basename "$f")"
	done
	ln -sfn "$stack/beacon/beacon.py" "$stack/klipper/klippy/extras/beacon.py"
}

# apply_patches <git tree> <directory with *.patch>
# Author and committer data come from the patch, so that everybody who runs
# this gets the same commit ids.
apply_patches() {
	local tree="$1" dir="$2" patch
	for patch in "$dir"/*.patch; do
		[ -e "$patch" ] || continue
		git -C "$tree" -c user.name=ratos-klipper-update -c user.email=noreply@invalid \
			-c advice.mergeConflict=false am -q --whitespace=nowarn --committer-date-is-author-date --keep-cr "$patch" \
			|| die "patch does not apply: $patch"
	done
}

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

# ratos_image: build the Debian 11 image if needed and print its name
ratos_image() {
	docker build -q -t ratos-klipper-update-debian11 "$ROOT/tests/ratos-debian" >/dev/null ||
		die "cannot build the Debian 11 image"
	echo ratos-klipper-update-debian11
}
