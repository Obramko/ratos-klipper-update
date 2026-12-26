#!/usr/bin/env bash
# Export the configurator's sources (without board binaries) and install the
# web app's dependencies. Usage: export-configurator-src.sh <commit> <target>
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
commit="$1" tree="$2"
[ "$(cat "$tree/COMMIT" 2>/dev/null)" = "$commit" ] && exit 0
rm -rf "$tree"
mkdir -p "$tree"
git -C "$UPSTREAM/ratos-configurator" ls-tree -r --name-only "$commit" \
	| grep -vE '^configuration/.*\.(bin|uf2|hex|elf)$' \
	| xargs -d '\n' git -C "$UPSTREAM/ratos-configurator" archive "$commit" | tar -x -C "$tree"
"$ROOT/scripts/configurator-container.sh" "$tree" npx -y pnpm@9.1.0 install --frozen-lockfile
echo "$commit" > "$tree/COMMIT"
