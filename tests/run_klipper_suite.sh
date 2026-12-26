#!/usr/bin/env bash
# Run Klipper's own regression suite (scripts/test_klippy.py) on the pinned
# release and on the fork. Needs docker for the AVR and ARM compilers.
# The PRU test is skipped: its compiler is a separate download.
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"
SUITE="$BUILD/suite"
DICTS="$SUITE/dict"

if [ ! -d "$DICTS" ]; then
	image="$(ratos_image)"
	fresh_tree "$UPSTREAM/klipper" "$KLIPPER_COMMIT" "$SUITE/firmware"
	rm -f "$SUITE/firmware/test/configs/"{pru,ar100}*.config
	mkdir -p "$DICTS.tmp"
	docker run --rm --user "$(id -u):$(id -g)" -v "$SUITE:/suite" -w /suite "$image" bash -c '
		build() {
			name=$(basename "$1" .config); tree=/tmp/$name
			cp -r /suite/firmware "$tree"; cp "$1" "$tree/.config"
			{ make -C "$tree" olddefconfig && make -C "$tree"; } >"/suite/$name.log" 2>&1 \
				&& cp "$tree/out/klipper.dict" "/suite/dict.tmp/$name.dict" \
				|| echo "FAILED $name"
			rm -rf "$tree"
		}
		export -f build
		ls /suite/firmware/test/configs/*.config | xargs -P 8 -I{} bash -c "build {}"'
	mv "$DICTS.tmp" "$DICTS"
fi

# run_suite <name> <tree>
run_suite() {
	local name="$1" tree="$2" test failed=0 passed=0
	# Build the C helper once. Klippy v0.14.0 also needs it: it crashes on a
	# checkout without a single ignored or changed file.
	(cd "$tree/klippy" && "$ROOT/.venv/bin/python" -c "import chelper; chelper.get_ffi()")
	for test in "$tree"/test/klippy/*.test; do
		case "$test" in */pru.test) continue ;; esac
		# leave the PRU printers out of the list of all printers
		sed -i '/^DICTIONARY pru.dict/,/^$/d' "$tree/test/klippy/printers.test"
		echo "$test"
	done | (cd "$tree" && xargs -P 8 -I{} sh -c '
		dir=$(mktemp -d); cd "$dir" && ln -s "$1"/* . &&
		if timeout 600 "$2" scripts/test_klippy.py -d "$3" "$4" >"$dir.log" 2>&1
		then echo "ok $(basename "$4")"; else echo "FAILED $(basename "$4")"; tail -5 "$dir.log"; fi
		rm -rf "$dir" "$dir.log"' _ "$tree" "$ROOT/.venv/bin/python" "$DICTS" {}) \
		| sort > "$SUITE/$name.txt"
	passed=$(grep -c '^ok' "$SUITE/$name.txt" || true)
	failed=$(grep -c '^FAILED' "$SUITE/$name.txt" || true)
	say "$name: $passed passed, $failed failed"
}
fresh_tree "$UPSTREAM/klipper" "$KLIPPER_COMMIT" "$SUITE/pristine"
"$ROOT/scripts/build-klipper-fork.sh" "$SUITE/fork"
run_suite pristine "$SUITE/pristine"
run_suite fork "$SUITE/fork"
diff "$SUITE/pristine.txt" "$SUITE/fork.txt" && say "same result on both"
