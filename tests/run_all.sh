#!/usr/bin/env bash
# Run every offline check. Usage: run_all.sh [Beacon commit]
# Output of each check: build/results/. Run rebuild.sh first.
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"
RESULTS="$BUILD/results"
PYTHON="$ROOT/.venv/bin/python"
beacon="${1:-$BEACON_COMMIT}"
failed=0
rm -rf "$RESULTS" && mkdir -p "$RESULTS"

# check <name> <command...>: run it, keep the output, print one line
check() {
	local name="$1" log="$RESULTS/$1.log"; shift
	if "$@" > "$log" 2>&1; then
		printf 'ok      %-24s %s\n' "$name" "$(grep -E '^Ran |^compare:|^==>|passed|^RESULT' "$log" | tail -n 1 | tr -d '\n')"
	else
		printf 'FAILED  %-24s see %s\n' "$name" "$log"
		return 1
	fi
}
# wait_all <pid...>
wait_all() { local pid; for pid in "$@"; do wait "$pid" || failed=1; done; }

"$ROOT/scripts/build-stack.sh" "$beacon"
cd "$ROOT/tests"
[ -d "$BUILD/reference" ] || check record "$PYTHON" differential.py record --jobs 14 || exit 1
check differential "$PYTHON" differential.py compare --jobs 14 --lines 400 || failed=1

pids=()
for test in test_*.py; do
	check "${test%.py}" "$PYTHON" -m unittest "${test%.py}" & pids+=($!)
done
wait_all "${pids[@]}"

pids=()
check migration ./test_migration.sh & pids+=($!)
check klipper-suite ./run_klipper_suite.sh & pids+=($!)
check plugin-suite bash -c "cd '$UPSTREAM/klipper-phase-correction' && '$PYTHON' -m unittest discover -s tests -p 'test_*.py'" & pids+=($!)
check plugin-platform ./run_plugin_platform.sh & pids+=($!)
wait_all "${pids[@]}"
[ "$failed" = 0 ] && say "Everything passed (Beacon $beacon)" || die "some checks failed"
