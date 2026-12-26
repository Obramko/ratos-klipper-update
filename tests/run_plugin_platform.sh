#!/usr/bin/env bash
# Run the phase correction plugin's own cross-firmware check: untouched
# Klipper v0.14.0 against our Klipper fork. Needs setup-env.sh.
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"
work="$BUILD/platform"
plugin="$UPSTREAM/klipper-phase-correction"
fresh_tree "$UPSTREAM/klipper" "$KLIPPER_COMMIT" "$work/release"
"$ROOT/scripts/build-klipper-fork.sh" "$work/fork"
for tree in release fork; do
	ln -sfn "$plugin/phase_correction" "$work/$tree/klippy/extras/phase_correction"
	(cd "$work/$tree/klippy" && "$ROOT/.venv/bin/python" -c "import chelper; chelper.get_ffi()")
done
# "python -m klippy.parsedump" needs msgproto on the path, but not klippy.py,
# which would hide the klippy directory.
mkdir -p "$work/out" "$work/path"
ln -sfn "$work/release/klippy/msgproto.py" "$work/path/msgproto.py"
PYTHONPATH="$work/path" A="$work/release" B="$work/fork" PY="$ROOT/.venv/bin/python" W="$work/out" \
	"$plugin/tests/run_platform.sh" "$@"
