#!/usr/bin/env bash
# Copy the owner's config from printer/ (not in git) to tests/config/owner/,
# without comments, spool numbers and anything Moonraker-related.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
from="$ROOT/printer/config" to="$ROOT/tests/config/v-core-4-idex-owner"
rm -rf "$to"
mkdir -p "$to/ratos_generated"
for file in RatOS.cfg ratos_generated/dc-endstop.cfg ratos_generated/adjust-y-max.cfg; do
	cp "$from/$file" "$to/$file"
done
grep -vE '^#([^*]|$)' "$from/printer.cfg" | cat -s > "$to/printer.cfg"
grep -vE 'spool_id' "$from/ratos-variables.cfg" > "$to/ratos-variables.cfg"
