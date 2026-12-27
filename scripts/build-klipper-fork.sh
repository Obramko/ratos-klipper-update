#!/usr/bin/env bash
# Rebuild the Klipper fork: the pinned upstream release plus the
# commits in klipper/patches/ (RatOS's six and one of ours). The commit ids are reproducible.
# Usage: build-klipper-fork.sh [target directory, default build/new/klipper]
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
target="$(realpath -m "${1:-$BUILD/new/klipper}")"
fresh_tree "$UPSTREAM/klipper" "$KLIPPER_COMMIT" "$target"
git -C "$target" checkout -q -B "$KLIPPER_FORK_BRANCH"
apply_patches "$target" "$ROOT/klipper/patches"
say "Klipper fork: $(git -C "$target" rev-parse HEAD), tree $(git -C "$target" rev-parse 'HEAD^{tree}')"
