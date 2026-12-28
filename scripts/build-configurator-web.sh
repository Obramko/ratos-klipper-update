#!/usr/bin/env bash
# Build the configurator's deployment branch from source, the way RatOS's
# workflow publish-v2.1.x.yml does it, with our changes on top.
# Usage: build-configurator-web.sh [--unchanged] [target]
#   --unchanged  RatOS's source as it is, to compare with RatOS's own build
# The target (build/web/fork or build/web/unchanged) becomes a git tree with
# two branches: "source", and the one the printer follows. See docs/web-build.md.
# Needs docker, the network and 2 to 3 GB of free memory; don't run two at once.
# WEB_BRANCHES=<file> replaces configurator/web-branches, to try a branch out.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
# Needed files that are missing must stop the build, not start a download
export GIT_NO_LAZY_FETCH=1
unchanged=
if [ "${1:-}" = --unchanged ]; then unchanged=1; shift; fi
name=fork; [ -z "$unchanged" ] || name=unchanged
target="$(realpath -m "${1:-$BUILD/web/$name}")"
case "$target" in "$BUILD"/*) ;; *) die "refusing to replace $target" ;; esac
upstream="$UPSTREAM/ratos-configurator"
workflow=.github/workflows/publish-v2.1.x.yml
[ "$(git -C "$upstream" rev-parse "$CONFIGURATOR_SOURCE_COMMIT:$workflow")" = "$CONFIGURATOR_WORKFLOW_BLOB" ] ||
	die "RatOS changed how it builds. Compare $workflow with this script, then update CONFIGURATOR_WORKFLOW_BLOB"

# --- The source: RatOS's commit, our patches, our branches ---

# Firmware binaries stay out of the work tree; git still has their ids
rm -rf "${target:?}"
mkdir -p "$(dirname "$target")"
git init -q "$target"
echo "$(realpath "$upstream")/.git/objects" > "$target/.git/objects/info/alternates"
git -C "$target" remote add origin "$CONFIGURATOR_URL"
git -C "$target" config remote.origin.promisor true
git -C "$target" config remote.origin.partialclonefilter blob:none
git -C "$target" config gc.auto 0
git -C "$target" sparse-checkout set --no-cone '/*' '!*.bin' '!*.uf2' '!*.hex' '!*.elf'
git -C "$target" checkout -q -b source "$CONFIGURATOR_SOURCE_COMMIT"

if [ -z "$unchanged" ]; then
	apply_patches "$target" "$ROOT/configurator/patches"
	apply_patches "$target" "$ROOT/configurator/web-patches"
	while read -r branch commit; do
		case "$branch" in ''|'#'*) continue ;; esac
		tip="$(git -C "$upstream" rev-parse --verify -q "refs/heads/$branch")" || die "no branch $branch in $upstream"
		[[ "$commit" =~ ^[0-9a-f]{8,}$ && "$tip" = "$commit"* ]] ||
			die "$branch is at $tip, but configurator/web-branches says $commit"
		base="$(git -C "$upstream" merge-base "$CONFIGURATOR_SOURCE_COMMIT" "$tip")"
		[ -z "$(git -C "$upstream" rev-list --merges "$base..$tip")" ] || die "$branch has merge commits"
		series="$(mktemp -d)"
		git -C "$upstream" format-patch -q --binary --full-index -o "$series" "$base..$tip"
		apply_patches "$target" "$series"
		rm -rf "$series"
	done < "${WEB_BRANCHES:-$ROOT/configurator/web-branches}"

	# The update pipeline must point at the Klipper this repository builds
	pinned="$(sed -n '/^\[update_manager klipper\]/,/^\[/s/^pinned_commit: *//p' "$target/configuration/moonraker.conf")"
	klipper="$(git -C "$BUILD/fork/klipper" rev-parse HEAD)" || die "run build-klipper-fork.sh first"
	[ "$pinned" = "$klipper" ] ||
		die "moonraker.conf pins Klipper $pinned, but build-klipper-fork.sh made $klipper"
	grep -qF "\"$KLIPPER_FORK_URL\"" "$target/configuration/scripts/klipper-fork-migration.sh" &&
		grep -qF "TARGET_BRANCH=\"$KLIPPER_FORK_BRANCH\"" "$target/configuration/scripts/klipper-fork-migration.sh" ||
		die "klipper-fork-migration.sh does not match fork.conf"
fi
source_commit="$(git -C "$target" rev-parse HEAD)"

# --- The build: the same steps, versions and path as on GitHub ---

# The path ends up in the built files, so the tree is mounted where GitHub has it.
# The network is needed for the packages and for Google's fonts.
work=/home/runner/work/RatOS-configurator/RatOS-configurator
mkdir -p "$BUILD/web/home"
say "Building in $CONFIGURATOR_NODE_IMAGE"
docker run --rm --init --user "$(id -u):$(id -g)" \
	-v "$target:$work" -v "$target/.git:$work/.git:ro" -v "$BUILD/web/home:/home/runner" -w "$work/src" \
	-v "$ROOT/scripts/sorted-readdir.cjs:/sorted-readdir.cjs:ro" -e NODE_OPTIONS="--require /sorted-readdir.cjs" \
	-e HOME=/home/runner -e CI=true -e NEXT_TELEMETRY_DISABLED=1 \
	"$CONFIGURATOR_NODE_IMAGE" bash -euc '
		pnpm() { npx -y "pnpm@$0" "$@"; }
		pnpm install --frozen-lockfile --store-dir "$HOME/pnpm-store"
		pnpm build
		pnpm build:cli' "$CONFIGURATOR_PNPM" ||
	die "the build failed"
[ -z "$(git -C "$target" status --porcelain)" ] ||
	die "the build changed files of the source: $(git -C "$target" status --porcelain | head)"

# --- The deployment branch ---

cd "$target/src"
# The list comes from RatOS's workflow
read -r -a remove < <(sed -n 's/^ *run: rm -rf //p' "../$workflow") ||
	die "RatOS's workflow no longer says which files to delete"
for file in "${remove[@]}"; do
	[[ "$file" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]*$ ]] || die "unexpected file name in RatOS's workflow: $file"
done
rm -rf "${remove[@]}"
cd ..
mv src app
sed -i 's|/src/scripts|/app/scripts|g' app/.env
rm -rf .github

git checkout -q -b "$CONFIGURATOR_FORK_BRANCH"
git add -A
git add --renormalize configuration
tree="$(git write-tree)"

# A printer updates with "git pull", so the new commit must come after the one
# published now. RatOS's own deployment commit is a second parent when it is new.
published="$CONFIGURATOR_COMMIT"
parents=(-p "$published")
if [ -z "$unchanged" ]; then
	published="$CONFIGURATOR_FORK_PUBLISHED_COMMIT"
	git cat-file -e "$published^{commit}" 2>/dev/null ||
		git fetch -q --filter=blob:none "$CONFIGURATOR_FORK_URL" "$CONFIGURATOR_FORK_BRANCH"
	git cat-file -e "$published^{commit}" 2>/dev/null ||
		die "$published is not in $CONFIGURATOR_FORK_URL ($CONFIGURATOR_FORK_BRANCH)"
	parents=(-p "$published")
	git merge-base --is-ancestor "$CONFIGURATOR_COMMIT" "$published" || parents+=(-p "$CONFIGURATOR_COMMIT")
fi

suffix=" for Klipper $KLIPPER_TAG"
[ -z "$unchanged" ] || suffix=" (own build)"
commit="$({
	echo "$(git log -1 --format=%s "$CONFIGURATOR_COMMIT")$suffix"
	echo
	echo "Built from $source_commit,"
	echo "which is RatOS's $CONFIGURATOR_SOURCE_COMMIT and these changes:"
	echo
	git log --reverse --format='- %s' "$CONFIGURATOR_SOURCE_COMMIT..$source_commit"
} | git -c user.name=ratos-klipper-update -c user.email=noreply@invalid commit-tree "$tree" "${parents[@]}")"
git reset -q --soft "$commit"
[ -z "$(git status --porcelain)" ] || die "the work tree differs from the commit"
say "Source: $source_commit"
say "Deployment: $commit, $(git diff --name-only "$published" "$commit" | wc -l) files differ from $published"
