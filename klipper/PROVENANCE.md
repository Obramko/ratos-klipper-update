# Klipper fork: where it comes from

| | |
|---|---|
| Base | Klipper release `v0.14.0`, commit `c9559fa04ec6b11fb1a9a1610903546319fcf310` |
| Added | the six commits RatOS keeps on its own fork (`Rat-OS/klipper`, branch `ratos/v2.1.x`, `2817b348e23c779b68ae5f27f2b9b9af8cfcf0da`), re-applied in `patches/` with their author, and one of our own (0007) |
| Files changed | `klippy/extras/bed_mesh.py`, `klippy/extras/gcode_macro.py`, `klippy/extras/homing.py` |
| Result | `74a002d5ceceb0c1e813b3d1e648cb29c364d07b`, tree `1c57a6a6238f32b4c6c7ce5e962aaba1cc70b326` |
| Rebuild | `scripts/build-klipper-fork.sh`; the ids above come out the same every time |

The firmware sources are those of the release: no patch touches `src/`.

## The added patch

0007 puts a check back that the old stack had. When Beacon stops the bed because of something metal close to its coil, it reports an infinite distance. Beacon's own homing code refused that with an error; homing through a probe session in v0.14.0 takes it as the new Z position. In batch mode the three Z motors then got stray steps for as long as the recording ran. Klipper's master branch had the same code on 22 Dec 2026, so this can go to Klipper or Beacon as a bug report.

## What differs from RatOS's commits

| Patch | Conflict with the release | Resolution |
|---|---|---|
| 0001 | logging of mesh points | RatOS's `log_points` and `log_points_truncate` options are kept |
| 0002 | `probe_finalize` receives `ProbeResult` values now | the release's code, with RatOS's pauses for other tasks put back between the steps |
| 0004 | macro status is now read under `reactor.assert_no_pause()` | RatOS's warnings about slow status calls are placed around that guard |
| 0003, 0005, 0006 | none | unchanged |
