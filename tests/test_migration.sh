#!/usr/bin/env bash
# Test RatOS's klipper-fork-migration.sh in a container without network, on
# small stand-in repositories. RatOS's scripts never run on this machine
# itself. Usage: test_migration.sh [configuration dir]
# The default is the ported stack; RatOS's own version must fail these cases.
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"
source "$ROOT/fork.conf"
CONFIGURATION="$(realpath "${1:-$BUILD/new/configurator/configuration}")"

if [ "${INSIDE:-}" != 1 ]; then
	image="$(ratos_image)"
	exec docker run --rm --network none --user pi \
		-v "$ROOT/tests:/repo/tests:ro" -v "$ROOT/scripts:/repo/scripts:ro" \
		-v "$ROOT/fork.conf:/repo/fork.conf:ro" -v "$CONFIGURATION:/configuration:ro" \
		-v "$BUILD/old/configurator/configuration:/stock:ro" \
		-e INSIDE=1 "$image" bash ${TRACE:+-x} /repo/tests/test_migration.sh /configuration
fi

set +e  # failures are what we test for
mkdir -p "$HOME/bin" && cd "$HOME"
git config --global user.name test
git config --global user.email test@invalid
git config --global init.defaultBranch master

# Stand-ins for GitHub. The script compares URLs as text, so only "git fetch"
# is redirected to them.
for name in official ratos fork; do git init -q --bare "$HOME/$name.git"; done
real_git="$(command -v git)"
cat > bin/git <<EOF
#!/bin/bash
[ "\$1" != fetch ] || set -- -c "url.$HOME/official.git.insteadOf=$KLIPPER_URL" \\
	-c "url.$HOME/ratos.git.insteadOf=$RATOS_KLIPPER_URL" \\
	-c "url.$HOME/fork.git.insteadOf=$KLIPPER_FORK_URL" "\$@"
exec "$real_git" "\$@"
EOF
chmod +x bin/git
export PATH="$HOME/bin:$PATH"

git init -q seed && cd seed
commit() { echo "$1" > version; git add version; git commit -q -m "$1"; git rev-parse HEAD; }
commit release >/dev/null
git push -q "$HOME/official.git" HEAD:master
STOCK=$(commit "RatOS changes")
git push -q "$HOME/ratos.git" "HEAD:$RATOS_KLIPPER_BRANCH"
git reset -q --hard HEAD~1
PINNED=$(commit "port")
NEXT=$(commit "after the pinned commit")
git push -q "$HOME/fork.git" "HEAD:$KLIPPER_FORK_BRANCH"
cd ..

# prepare_scripts <source> <dir> <pinned commit>
prepare_scripts() {
	mkdir -p "$2"
	cp -r "$1/scripts" "$1/moonraker.conf" "$2"
	sed -i "/^\[update_manager klipper\]/,/^\[/s/^pinned_commit:.*/pinned_commit: $3/" "$2/moonraker.conf"
}
prepare_scripts /configuration ported "$PINNED"
prepare_scripts /stock stock "$STOCK"

# printer <origin URL>: ~/klipper as stock RatOS leaves it
printer() {
	rm -rf klipper
	git clone -q official.git klipper
	git -C klipper remote set-url origin "$1"
	git -C klipper remote add ratos-fork "$RATOS_KLIPPER_URL"
	(cd klipper && git fetch -q ratos-fork && git checkout -q -b "$RATOS_KLIPPER_BRANCH" "ratos-fork/$RATOS_KLIPPER_BRANCH")
	mkdir -p klipper/klippy && echo "link" > klipper/klippy/ratos.py
}
migrate() {
	cat > .ratos.env.system <<-EOF
		RATOS_USERNAME=pi
		RATOS_USERGROUP=pi
		KLIPPER_DIR=$HOME/klipper
		RATOS_PRINTER_DATA_DIR=$HOME/printer_data
		MOONRAKER_DIR=$HOME/moonraker
		KLIPPER_ENV=$HOME/klippy-env
	EOF
	bash "$HOME/$1/scripts/klipper-fork-migration.sh" --skip-ownership > migration.log 2>&1
}
failed=0
check() {
	if [ "$2" = "$3" ]; then echo "ok     $1"; else echo "FAILED $1: expected '$2', got '$3'"; grep -E 'ERROR|FATAL' migration.log | head -3; failed=1; fi
}
state() {
	echo "$(git -C klipper rev-parse HEAD) $(git -C klipper branch --show-current) $(git -C klipper rev-parse --abbrev-ref '@{upstream}')"
}
# The test bench itself: RatOS's own script moves a fresh Klipper to its fork
printer "$KLIPPER_URL"; before="$(state)"; git -C klipper checkout -q master
migrate stock; check "unmodified RatOS script works here" "$before" "$(state)"

GOOD="$PINNED $KLIPPER_FORK_BRANCH ratos-fork/$KLIPPER_FORK_BRANCH"

printer "$KLIPPER_URL"; migrate ported
check "origin at Klipper3d" "$GOOD" "$(state)"
check "origin at Klipper3d: remote follows the fork" "$KLIPPER_FORK_URL" "$(git -C klipper remote get-url ratos-fork)"
check "untracked module links survive" link "$(cat klipper/klippy/ratos.py)"
migrate ported; check "second run succeeds" 0 $?
check "second run changes nothing" "$GOOD" "$(state)"
git -C klipper reset -q --hard "$NEXT"; migrate ported
check "moved off the pinned commit" "$GOOD" "$(state)"

printer "$RATOS_KLIPPER_URL"; migrate ported
check "origin at Rat-OS" "$GOOD" "$(state)"

printer "$KLIPPER_FORK_URL"; migrate ported
check "origin at the fork" "$GOOD" "$(state)"

printer "$KLIPPER_URL"; before="$(state)"; echo changed > klipper/version
migrate ported; check "local changes are refused" 3 $?
check "local changes are kept" "$before changed" "$(state) $(cat klipper/version)"

printer https://example.invalid/klipper.git; before="$(state)"
migrate ported; check "unknown origin is refused" 2 $?
check "unknown origin is left alone" "$before" "$(state)"

printer "$KLIPPER_URL"; before="$(state)"; migrate ported
check "before going back to stock" "$GOOD" "$(state)"
migrate stock
check "stock RatOS takes it back" "$before" "$(state)"
check "stock RatOS restores the remote" "$RATOS_KLIPPER_URL" "$(git -C klipper remote get-url ratos-fork)"

exit $failed
