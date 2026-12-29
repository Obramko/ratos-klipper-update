#!/usr/bin/env bash
# Rebuild everything from the pinned upstream commits: both fork branches in
# build/fork/klipper and build/web/fork, and the stacks for the offline tests.
# Nothing is pushed. Needs git, docker, uv and 2 to 3 GB of free memory.
# Then run tests/run_all.sh and the checks in docs/web-build.md.
source "$(dirname "${BASH_SOURCE[0]}")/scripts/lib.sh"
cd "$ROOT"
scripts/fetch-upstreams.sh
scripts/setup-env.sh
scripts/setup-moonraker.sh
scripts/build-dicts.sh
scripts/build-klipper-fork.sh "$BUILD/fork/klipper"
scripts/build-configurator-web.sh "$BUILD/web/fork"
scripts/build-stack.sh
# The tests must run what is published. The stack leaves out pictures and
# binaries, so files that only the fork has are fine.
differences="$(diff -rq --strip-trailing-cr "$BUILD/new/configurator/configuration" "$BUILD/web/fork/configuration" |
	grep -v "^Only in $BUILD/web/fork/" || true)"
[ -z "$differences" ] || die "the offline tests would not test what the fork has:
$differences"
say "Done. Fork branches: build/fork/klipper and build/web/fork"
