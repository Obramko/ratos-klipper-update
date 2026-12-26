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
