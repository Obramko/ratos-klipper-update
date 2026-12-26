#!/usr/bin/env bash
# Run a command inside RatOS's web app sources in a Node 20 container.
# Usage: configurator-container.sh <source tree> <command...>
# The tree is the only writable mount besides build/generated (as /out).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
tree="$(cd "$1" && pwd)"; shift
mkdir -p "$BUILD/generated" "$BUILD/node-home"
exec docker run --rm --user "$(id -u):$(id -g)" \
	-v "$tree:/work" -v "$BUILD/generated:/out" -v "$BUILD/node-home:/home/node" \
	-e HOME=/home/node -e CI=1 -e USER=node \
	-e NEXT_PUBLIC_KLIPPER_HOSTNAME=localhost -e RATOS_CONFIGURATION_PATH=/work/configuration -e RATOS_SCRIPT_DIR=/work/src/scripts \
	-e KLIPPER_CONFIG_PATH=/tmp/config -e KLIPPER_DIR=/tmp/klipper -e KLIPPER_ENV=/tmp/klippy-env \
	-e MOONRAKER_DIR=/tmp/moonraker -e LOG_FILE=/tmp/ratos.log -e RATOS_DATA_DIR=/tmp/ratos-data \
	-w /work/src node:20-bookworm bash -c 'mkdir -p /tmp/config /tmp/ratos-data; "$@"' _ "$@"
