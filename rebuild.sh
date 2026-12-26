#!/usr/bin/env bash
# Rebuild everything from the pinned upstream commits: both fork branches in
# build/fork and the stacks for the offline tests. Nothing is pushed.
# Needs git, docker and uv. Then run tests/run_all.sh.
source "$(dirname "${BASH_SOURCE[0]}")/scripts/lib.sh"
cd "$ROOT"
scripts/fetch-upstreams.sh
scripts/setup-env.sh
scripts/build-dicts.sh
scripts/build-klipper-fork.sh "$BUILD/fork/klipper"
scripts/build-configurator-fork.sh "$BUILD/fork/configurator"
scripts/build-stack.sh
say "Done. Fork branches: build/fork/klipper and build/fork/configurator"
