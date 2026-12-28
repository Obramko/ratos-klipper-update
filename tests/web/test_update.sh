#!/usr/bin/env bash
# Publish the web build and update a printer that has the version published now,
# with nothing but a normal push and a normal pull. Usage: test_update.sh [tree]
source "$(dirname "${BASH_SOURCE[0]}")/../../scripts/lib.sh"
export GIT_NO_LAZY_FETCH=1
tree="$(cd "${1:-$BUILD/web/fork}" && pwd)"
new="$(git -C "$tree" rev-parse "$CONFIGURATOR_FORK_BRANCH")"
old="$CONFIGURATOR_FORK_PUBLISHED_COMMIT"
branch="$CONFIGURATOR_FORK_BRANCH"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
objects="$(realpath "$UPSTREAM/ratos-configurator")/.git/objects"

# GitHub: has RatOS's commits and the published one
git init -q --bare "$work/github"
echo "$objects" > "$work/github/objects/info/alternates"
git -C "$tree" push -q "$work/github" "$old:refs/heads/$branch"

# The printer. Firmware binaries are left out, they are not on this computer.
git init -q "$work/printer"
echo "$work/github/objects" > "$work/printer/.git/objects/info/alternates"
git -C "$work/printer" remote add -t "$branch" origin "$work/github"
git -C "$work/printer" sparse-checkout set --no-cone '/*' '!*.bin' '!*.uf2' '!*.hex' '!*.elf'
git -C "$work/printer" fetch -q
git -C "$work/printer" checkout -q -b "$branch" --track "origin/$branch"
[ "$(git -C "$work/printer" rev-parse HEAD)" = "$old" ] || die "the printer does not start at $old"
mkdir -p "$work/printer/app/node_modules" && touch "$work/printer/app/node_modules/installed"
printf '#!/bin/sh\ntouch "%s/hook-ran"\n' "$work" > "$work/printer/.git/hooks/post-merge"
chmod +x "$work/printer/.git/hooks/post-merge"

git -C "$tree" push -q "$work/github" "$new:refs/heads/$branch" || die "a normal push is refused"
git -C "$work/printer" fetch -q
# This is how Moonraker finds out whether a repository has diverged
git -C "$work/printer" merge-base --is-ancestor HEAD "origin/$branch" || die "Moonraker would call it diverged"
git -C "$work/printer" pull -q --ff-only || die "a normal pull is refused"
[ "$(git -C "$work/printer" rev-parse HEAD)" = "$new" ] || die "the printer is not at $new"
[ -z "$(git -C "$work/printer" status --porcelain)" ] || die "the update leaves changes behind"
[ -e "$work/hook-ran" ] || die "the hook that installs packages did not run"
[ -e "$work/printer/app/node_modules/installed" ] || die "the installed packages are gone"
say "A printer at ${old::8} updates to ${new::8} with a normal pull"
