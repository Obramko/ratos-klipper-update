# fix(vaoc): apply the 2mm limit of _VAOC_MOVE in both directions

`_VAOC_MOVE` is meant to ignore XY moves of more than 2 mm (04785fc9), but it compares the signed distances. The limit therefore only works in the positive direction: `_VAOC_MOVE X=3` is ignored, while `_VAOC_MOVE X=-3` moves the toolhead.

This compares the absolute values instead. Moves of up to and including 2 mm and all Z moves behave as before.

**Effect on the VAOC page**

The page already limits a drag to 1 mm, with a rubber band effect beyond that. By the formula in `@use-gesture`, the pointer has to travel more than 14 mm (in camera view scale) before the page sends more than 2 mm. At 1920x1080 and the default 160 px/mm the whole view is 12 mm wide at 1x zoom, so normal drags are not affected. Longer drags in the positive direction are already ignored today.

**Testing**

Run offline with Klipper in batch mode on a V-Core 4 IDEX configuration, checking the toolhead position after each move:

- X and Y at ±1 and ±2 mm: moves as before
- X and Y at +3 mm: ignored, as before
- X and Y at -3 mm: moved before this change, now ignored
- Z at ±0.5 and ±3 mm: moves as before

Not tested on a printer.
