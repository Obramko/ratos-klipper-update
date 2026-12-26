# Klipper fork: where it comes from

| | |
|---|---|
| Base | Klipper release `v0.14.0`, commit `c9559fa04ec6b11fb1a9a1610903546319fcf310` |
| Added | the six commits RatOS keeps on its own fork (`Rat-OS/klipper`, branch `ratos/v2.1.x`, `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da`), re-applied in `patches/` with their author |
| Files changed | `klippy/extras/bed_mesh.py`, `klippy/extras/gcode_macro.py` |
| Result | `f53a63abfc5cc618836a8e5736e2156d417fdf73`, tree `7545d1e0b1f445cdb02b8e1ab87e0eceaffaa3ea` |
| Rebuild | `scripts/build-klipper-fork.sh`; the ids above come out the same every time |

The firmware sources are those of the release: no patch touches `src/`.

## What differs from RatOS's commits

| Patch | Conflict with the release | Resolution |
|---|---|---|
| 0001 | logging of mesh points | RatOS's `log_points` and `log_points_truncate` options are kept |
| 0002 | `probe_finalize` receives `ProbeResult` values now | the release's code, with RatOS's pauses for other tasks put back between the steps |
| 0004 | macro status is now read under `reactor.assert_no_pause()` | RatOS's warnings about slow status calls are placed around that guard |
| 0003, 0005, 0006 | none | unchanged |
