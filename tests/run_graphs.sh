#!/usr/bin/env bash
# Let RatOS's own scripts turn the measurements of the commissioning run into
# graphs, with each stack's Klipper, in Debian 11 like on the printer.
# Usage: run_graphs.sh <folder test_commissioning.py has written>
# It holds old/ and new/ with the CSV files and the commands the macros sent.
source "$(dirname "${BASH_SOURCE[0]}")/../scripts/lib.sh"
data="$(realpath "$1")"
image="$(ratos_image)"
for stack in old new; do
	rm -rf "$data/$stack/graphs" && mkdir -p "$data/$stack/graphs"
	docker run --rm --network none --user "$(id -u):$(id -g)" \
		-e USER=pi -e HOME=/tmp/home -e MPLCONFIGDIR=/tmp/home \
		-v "$BUILD/$stack/klipper:/klipper:ro" \
		-v "$BUILD/$stack/configurator/configuration:/ratos:ro" \
		-v "$data/$stack:/data:ro" -v "$data/$stack/graphs:/graphs" \
		"$image" bash -c '
			mkdir -p /tmp/home/printer_data/config
			ln -s /klipper /tmp/home/klipper
			ln -s /graphs /tmp/home/printer_data/config/input_shaper
			cp /data/*.csv /tmp/
			while read -r script parameters; do
				echo "==> $script $parameters"
				/ratos/scripts/"$script" $parameters 2>&1 || echo "FAILED"
			done < /data/commands' > "$data/$stack/graphs.log" &
done
wait
for stack in old new; do
	[ "$(grep -c '^==>' "$data/$stack/graphs.log")" = "$(wc -l < "$data/$stack/commands")" ] ||
		die "$stack: not every script ran"
	grep -E 'FAILED|Error|ERROR' "$data/$stack/graphs.log" && die "$stack: a script failed"
	ls "$data/$stack/graphs" | sed -E 's/_[0-9]{4}-[0-9-]+\.png$//' | sort -u > "$data/$stack/images"
done
cmp "$data/old/images" "$data/new/images" || die "the graphs differ in number or name"
say "$(wc -l < "$data/new/commands") scripts ran on both stacks, $(wc -l < "$data/new/images") graphs each"
