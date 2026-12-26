#!/usr/bin/env bash
# Create the local Python 3.9 environment (the version RatOS images use).
# Everything, including the interpreter, stays inside this directory.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
command -v uv >/dev/null || die "uv is required: https://docs.astral.sh/uv/"

export UV_PYTHON_INSTALL_DIR="$ROOT/.venv-python"
export UV_PYTHON_PREFERENCE=only-managed
[ -x "$ROOT/.venv/bin/python" ] || uv venv -q --python 3.9 "$ROOT/.venv"

req="$(mktemp -d)"
trap 'rm -rf "$req"' EXIT
git -C "$UPSTREAM/klipper" show "$KLIPPER_COMMIT:scripts/klippy-requirements.txt" > "$req/klipper.txt"
git -C "$UPSTREAM/ratos-configurator" show "$CONFIGURATOR_COMMIT:configuration/klippy/requirements.txt" > "$req/ratos.txt"
VIRTUAL_ENV="$ROOT/.venv" uv pip install -q -r "$req/klipper.txt" -r "$req/ratos.txt"
VIRTUAL_ENV="$ROOT/.venv" uv pip freeze
