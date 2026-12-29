#!/usr/bin/env bash
# Check out the Moonraker that RatOS pins in build/moonraker and install its
# Python packages in .venv-moonraker. Only tests/test_spoolman_idex.py needs it.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
command -v uv >/dev/null || die "uv is required: https://docs.astral.sh/uv/"
conf="$(git -C "$UPSTREAM/ratos-configurator" show "$CONFIGURATOR_COMMIT:configuration/moonraker.conf")"
commit="$(sed -n '/^\[update_manager moonraker\]/,/^\[/s/^pinned_commit: *//p' <<< "$conf")"
[ -n "$commit" ] || die "RatOS's moonraker.conf pins no Moonraker"
ensure_clone "$UPSTREAM/moonraker" "$MOONRAKER_URL" --filter=blob:none
ensure_commit "$UPSTREAM/moonraker" "$MOONRAKER_URL" master "$commit"
# A shared clone cannot fetch what a partial clone has left out
rm -rf "$BUILD/moonraker"
mkdir -p "$BUILD/moonraker"
git -C "$UPSTREAM/moonraker" archive "$commit" | tar -x -C "$BUILD/moonraker"

export UV_PYTHON_INSTALL_DIR="$ROOT/.venv-python"
export UV_PYTHON_PREFERENCE=only-managed
[ -x "$ROOT/.venv-moonraker/bin/python" ] || uv venv -q --python 3.9 "$ROOT/.venv-moonraker"
grep -v '^--find-links' "$BUILD/moonraker/scripts/moonraker-requirements.txt" |
	VIRTUAL_ENV="$ROOT/.venv-moonraker" uv pip install -q -r -
say "Moonraker $commit is ready in build/moonraker"
