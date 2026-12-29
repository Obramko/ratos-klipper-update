# RatOS 2.1.x on mainline Klipper v0.14.0: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task by task. Do not start until the owner explicitly starts phase 2.

**Status:** carried out on 2026-12-26 and 27. The port exists and passes the offline checks; nothing has been tested on hardware. The text below is the plan as agreed, with later corrections where it turned out wrong. Results and open points: [RISKS.md](RISKS.md).

**Goal:** run a RatRig V-Core 4 500 IDEX on a pinned mainline Klipper release with RatOS (configurator, macros, VAOC, IDEX toolshift) still working, so that `klipper-phase-correction` can attach to the step generator.

**Architecture:** this repository stores a derivation, not forked trees. Scripts rebuild two branches from pristine upstreams: Klipper v0.14.0 plus the six RatOS commits and one safety check added after the final review, and RatOS-configurator v2.1.x plus a small patch set confined to `configuration/`. The behaviour of the unmodified RatOS stack is recorded first as the reference, and the port is compared against it in klippy batch mode.

**Tech stack:** Klipper host (Python, C `chelper`), bash, git patches, Python `unittest`, `arm-none-eabi-gcc` for the MCU dictionaries.

**Spec:** the owner's task brief. This file is both the design document and the plan.

## Global constraints

- Pin a release tag and record the exact commit.
- Keep the kinematics name `ratos_hybrid_corexy`, the `[dual_carriage]` section, `SET_DUAL_CARRIAGE` behaviour and the `printer.dual_carriage` keys the macros read. Config and macros stay unchanged.
- Minimal diff, no cleanup of RatOS code. Existing RatOS bugs are listed in section 12 and fixed later in separate branches, never inside the port.
- Offline tests cover every V-Core 4 and 4.1 variant in RatOS (section 6). Hardware tests cover only the owner's printer.
- No sudo, no system-wide installs, read-only access to the printer to look at and copy files (owner's permission, 2026-12-26), never to change, restart, move or flash anything. No forks and no push to any remote except `origin`, apart from what decision 2 in section 10 allows.
- Everything in `upstream/` is untrusted: its install and update scripts are never run.
- Where something is ambiguous, take the conservative option and list it as an open question.
- Nothing is ever described as tested on hardware.

---

## 1. What was verified, and what was not

"Verified" here means read in the source at the commits below, or computed with git. It does not mean executed.

| Repository | Commit read |
|---|---|
| Klipper3d/klipper | tag `v0.14.0` = `c9559fa04` (2026-11-20); master `f80637c29` |
| Rat-OS/klipper `ratos/v2.1.x` | `2817b348e` |
| Rat-OS/RatOS-configurator `v2.1.x` | `9a820c035` (2026-09-15) |
| Same, `v2.1.x-deployment-2` | `20e582a9f` ("RatOS-configurator v2.1.3") |
| beacon3d/beacon_klipper | `3ccd2e6` (2026-10-16) |
| tetsu97/klipper-phase-correction | `3872ac9` (v0.17.0) |
| Maximilian-Ha/RatOS-kalico | `0969e2d` |

### Your list, item by item

| # | Result |
|---|---|
| 1. Six commits on `b7233d1` | Confirmed: two files, +111/-39. |
| 2. 14 Python files | Confirmed, 6519 lines. One of them, `vaoc_led.py`, appears to be dead code (section 3). |
| 3. Removed APIs | Confirmed at v0.14.0, **except `corexy_stepper_alloc`**. It still exists in v0.14.0 and upstream `hybrid_corexy.py` still uses it. It was removed after the tag, in `f7e0207c4` (2026-12-03). It matters for the next Klipper bump, not for this one. |
| 4. `carriage_0` / `carriage_1` | Confirmed. |
| 5. Update pipeline | Mostly confirmed, with a nuance. The script checks only the URL of `origin` and never changes `origin`; it adds a second remote called `ratos-fork`. If your `origin` still points at Klipper3d, the allowlist is not what blocks a fork. The hardcoded fork URL, the branch name and the pin are. |
| 6. RatOS-kalico | Confirmed. Structure, risks and rollback approach are reused. |
| 7. V-Core IDEX report | Confirmed, but weaker than it looks: it was verified after `JOINT=1`, which the plugin documents as a test mode on an IDEX. It does not show that per-carriage calibration works on RatOS. |
| "The pinned Beacon module" | **There is no pin.** RatOS tracks Beacon with `channel: dev` and no `pinned_commit`. |

### The actual printer

Read over SSH on 2026-12-26, nothing changed. The copies in `./printer/` are gitignored and win over the stock definition.

| Item | Found |
|---|---|
| Klipper | `2817b348`, working tree clean, `origin` is Klipper3d, plus a `ratos-fork` remote |
| RatOS configurator | `20e582a9f` (v2.1.3), the commit audited here |
| Beacon module | `7c71e98` (2026-04-10), two commits behind the audited one; both later commits are for Kalico. Beacon firmware 2.1.0 |
| Python | 3.9.2, numpy 1.26.4, scipy 1.11.4, pygam 0.9.1 |
| MCUs | Octopus, both EBB42 boards, Beacon, **and a host MCU (`[mcu rpi]`) built in July 2024** |
| `safe_distance` | **55**, not the stock 70 |
| `[dual_carriage]` | `position_max` and `position_endstop` 558.444, from `CONFIGURE_DC_ENDSTOP` |
| `[stepper_y]` | `position_max` 533.65 |
| Drivers | 9 x TMC2209; 16 microsteps on X, Y and Z, 64 on the extruders |
| Extruders | `rotation_distance: 4.63`, commented in the file as the Orbiter 2 default |
| Other motion features | `[skew_correction]` with one profile per toolhead; `auto_align_on_mode_change: False` |
| Not used | `[axis_twist_compensation]`; custom macros with `SET_DUAL_CARRIAGE` or `G28` |

### Hazards that were not on the list

These came out of the audit. The first four can move the machine wrongly or stop it in the middle of a sequence.

1. **COPY and MIRROR entry.** Old `activate_dc_mode()` silently made carriage 0 PRIMARY before COPY/MIRROR. v0.14.0 raises `Must activate another carriage as PRIMARY first`. RatOS macros rely on the old behaviour in `idex.cfg:200`, `idex.cfg:279` and in every T0 to T1 shift (`toolheads.cfg:516-533`).
2. **Double Z offset in Beacon probing.** Probe results used to be `[x, y, z]`; they are now `(bed_x, bed_y, bed_z, test_x, test_y, test_z)`. Index 2 changed from the raw toolhead Z to Z minus the probe offset. `beacon_mesh.py` subtracts the proximity offset itself, so about 2 mm would be subtracted twice.
3. **Stale true-zero offset.** On v0.14.0, homing Z through `probe:z_virtual_endstop` no longer sends `homing:home_rails_end`. RatOS clears its true-zero correction in that event, so an old correction would survive `G28 Z`.
4. **Z left marked as homed after the unhomed Z-hop.** `ratos_homing.py` guards `note_z_not_homed()` with `hasattr`. The method is gone, so once the preceding `set_position()` call is fixed, the guard would skip silently.
5. **Every motor-off raises an exception.** `stepper_enable:motor_off` no longer passes `print_time`, but `named_offsets.py` requires it.

---

## 2. Release to pin

**Klipper `v0.14.0`, commit `c9559fa04`.**

The plugin needs `3ef4702e0` (v0.13.0-283, 24 Sep 2025). v0.14.0 is the only release tag that contains it, and the plugin's own error text asks for "Klipper v0.14+". Master is rejected because it moves and because it already contains the `corexy_stepper_alloc` removal.

The six RatOS commits do **not** apply cleanly: a trial `git merge-tree` conflicts in both `bed_mesh.py` (four regions) and `gcode_macro.py` (one region). They will be re-applied one by one with authorship preserved, and each conflict resolution documented.

---

## 3. Touchpoint audit

### Klipper side

| File | Needed change |
|---|---|
| `extras/bed_mesh.py` | Re-apply five commits: configurable point logging, yielding during large meshes and profile saves, lower `split_delta_z` minimum. Keep `ZMesh(params, name, reactor)`, which RatOS modules call. Adapt `probe_finalize` to one argument and named result fields. |
| `extras/gcode_macro.py` | Re-apply slow-render warnings around v0.14.0's `assert_no_pause()` block. |

The V-Core 4 IDEX config needs these: `split_delta_z: 0.001` is below the stock minimum, and `log_points` is not a stock option.

### RatOS modules (`configuration/klippy`)

| File | Needed change |
|---|---|
| `kinematics/ratos_hybrid_corexy.py` | See section 5. |
| `ratos_dual_carriage_extras.py` | `dual_carriage.axis` (used twice) becomes `get_axes()[0]`. The override passes the command through, so named carriages work. |
| `ratos_homing.py` | `homing_axes=[2]` becomes `"z"`; `note_z_not_homed()` becomes `clear_homing_state("z")`. |
| `named_offsets.py` | `_handle_motor_off` takes no argument; `Coord(*list)` becomes `Coord(list)` in two places. |
| `beacon_true_zero_correction.py` | Two callbacks take one argument; `p[2]` becomes `p.test_z`; `dual_carriage.dc[1].mode` becomes `get_status()['carriage_1']`; also listen to `homing:home_axes`, keeping the old event because Beacon still sends it for contact homing. |
| `beacon_mesh.py` | `_call_probe_finalize` and its callbacks take one argument; three uses of `positions[0][2]` become `.test_z`. |
| `ratos.py` | `dual_carriage.dc[1].mode` at line 1078 becomes `get_status()['carriage_1']`. |
| `resonance_generator.py` | `get_point()` returns three values; `prepare_test()` needs `is_z`; `toolhead.cmd_M204` moved to another class, so use `toolhead.set_max_velocities()`. |
| `z_offset_probe.py` | Smaller than expected: it does not use upstream probe helpers. Only `axis_twist_compensation.get_z_compensation_value()` is gone, and neither stock RatOS nor this printer configures that section. Leave it and list it. |
| `vaoc_led.py` | No change. It calls `led.setup_helper`, which exists in **neither** stack, and nothing loads it. The config uses the stock `[neopixel vaoc_led]`. |
| `beacon_adaptive_heat_soak.py`, `beacon_user_z_offset.py`, `fastconfig.py`, `gcode_shell_command.py` | No break found by reading. Load test only. |

No RatOS module name collides with a file in upstream `klippy/extras` or `klippy/kinematics`.

### Update pipeline (`configuration/`)

| File | Needed change |
|---|---|
| `scripts/klipper-fork-migration.sh` | Fork URL and target branch; list `Rat-OS/klipper` as a deprecated source so machines with that `origin` still migrate. |
| `moonraker.conf` | Klipper `pinned_commit`; `origin` and `primary_branch` of the configurator entry. |
| `klippy/requirements.txt` | No change expected. v0.14.0 does not require numpy. RatOS-kalico reports that `pygam==0.9.1` forces scipy below 1.12 and numpy below 1.28; to be checked by resolving the environment. |

The migration ends in `git reset --hard`, which fires no git hook. **The MCUs are therefore not reflashed automatically**, and UPGRADE.md must make that an explicit step.

### Beacon

Both the installed (`7c71e98`) and the current module have compatibility code for the new probe results, `clear_homing_state`, string homing axes and probe sessions, so no patch is expected. Klipper rewrote virtual-endstop homing on 2026-05-25, after the installed version was written, and Beacon's later commits concern only Kalico. By reading, the new path works. It remains one of the main hardware risks.

### Macros and config

No change needed. All `SET_DUAL_CARRIAGE` calls use index 0 or 1. `printer.probe.last_z_result` is deprecated but still present. For UPGRADE.md: `PID_CALIBRATE` results changed and the EI-type input shapers were redefined, so recalibration may be useful.

---

## 4. Approaches

### IDEX mode switching

| Approach | For | Against |
|---|---|---|
| **A. Small `DualCarriages` subclass inside `ratos_hybrid_corexy.py` (recommended)** | Macros and upstream files untouched; old rule in one place | One more class to maintain |
| B. Edit the macros | No Python override | Many call sites; breaks user macros; violates "macros unchanged" |
| C. Patch `idex_modes.py` in the Klipper fork | Works for all kinematics | Larger fork; conflicts on every bump |

**Alternative not chosen: `generic_cartesian`.** It can express this machine and is where upstream development goes. It would cost new `[carriage]` and `[stepper]` sections, changes to the configurator's TypeScript generator and to every RatOS module that reads `stepper_x` or `dual_carriage` settings, and a full re-validation of homing, because nothing could be compared one to one with the old stack any more. It becomes worth it if RatOS itself moves there.

### Delivering the configurator fork

| Approach | For | Against |
|---|---|---|
| **A. Overlay on the built deployment branch (recommended)** | Our patch touches only `configuration/`, so the built web app is identical; no Node build or CI | Must be re-run for each RatOS release |
| B. Fork the source branch and build in CI | Same as RatOS does it | Build chain and workflows to maintain for no functional difference |
| C. Patch the printer by hand | No configurator fork | The next RatOS update resets everything |

The `configuration/` trees of the source and deployment branches differ in seven files, all of them BTT Manta board files this printer does not use. The build script will check that none of our patched files are affected.

---

## 5. Porting the kinematics and the IDEX layer

Start from the RatOS file and bring over what current upstream `hybrid_corexy.py` does.

- **Unchanged:** the `inverted` option, multi-stepper rails, `corexy_stepper_alloc` signs (inverted: `stepper_x` `+`, `dual_carriage` `-`), the sign flips in `calc_position`, homing overshoot, `check_move`.
- **Changed:** `Coord` construction; `DualCarriages(printer, [rail_x], [rail_dc], axes=[0], safe_dist=[...])`; no step generator registration; `clear_homing_state()` instead of `note_z_not_homed()` and the motor-off handler; axis names in `set_position()`; `dc_module.home(homing_state, axis)`.
- **Subclass `RatOSDualCarriages(idex_modes.DualCarriages)`** overrides only `cmd_SET_DUAL_CARRIAGE`:
  - COPY or MIRROR on carriage 0 is refused, as today.
  - COPY or MIRROR on carriage 1 first checks that X is homed, then makes carriage 0 PRIMARY, then calls upstream.
  - Everything else goes straight to upstream.

### Known behaviour differences

1. **Range right after `G28 X` can be stricter.** The old stack restored carriage 0 with its full range; v0.14.0 also applies `safe_distance`. On this printer the result is the same: with T1 at 558.444 and `safe_distance` 55 the limit is 503.4, above T0's own 500. On the stock V-Core 4 IDEX 500 (`safe_distance: 70`) it would be 489.6, on the V-Core 4.1 IDEX 500 (61.85) 498.75. Decision: keep the new behaviour. RatOS's `HOME_X` also calls `SET_DUAL_CARRIAGE` right after `G28 X`, where both stacks apply `safe_distance`. `CONFIGURE_DC_ENDSTOP` only reads config values and writes a file, and VAOC selects a carriage before its X moves, so by reading neither is affected.
2. **Carriage names** become valid input next to 0 and 1. `MODE=INACTIVE` stays refused, as before. RatOS macros use neither.
3. **Range calculation** was rewritten. For two carriages it looks mathematically equivalent by reading; the differential test has to prove it.

---

## 6. Offline verification

### Reference tests on the existing RatOS stack come first

RatOS has no tests for its klippy modules. It has vitest tests for config generation and G-code processing. So the first step in phase 2 is to write tests against the **unmodified** stack and save its behaviour as the reference. The same tests then run on the port.

Each safety test must also fail on a deliberately broken port, for example without the carriage 0 switch or with `bed_z` in place of `test_z`. Otherwise it proves nothing.

### MCU dictionaries

Built from each stack's own Klipper source with RatOS's own `firmware.config` for `btt-octopus-11` (STM32F446), `btt-ebb42-12` (STM32G0B1, V-Core 4) and `ldo-orbitool-o2s` (V-Core 4.1). This is how Klipper's CI does it, and it also shows that the firmware for your boards compiles. The fallback is the prebuilt dictionary archive that Klipper's `docs/Debugging.md` links to.

Beacon's firmware is closed and has no published dictionary. Two layers:
1. Try the real `beacon.py` with a synthetic dictionary containing its commands. Batch mode returns dummy replies, so this may fail while reading calibration memory.
2. If it does, use a test double with Beacon's probe interface, plus unit tests that feed RatOS callbacks both old and new result formats.

### Differential test

**Variants.** RatOS defines six V-Core 4 models, each in 300, 400 and 500 mm: 18 configs. The owner's real config is the 19th. The generated IDEX configs use `safe_distance` 55, so two more variants set 70 and 61.85.

| Models | Kinematics | What the runs cover |
|---|---|---|
| V-Core 4, V-Core 4.1 | stock `corexy` | Homing, moves, limits, mesh, RatOS modules without IDEX |
| V-Core 4 Hybrid, V-Core 4.1 Hybrid | `ratos_hybrid_corexy` without `[dual_carriage]`, two X motors | The same, plus the multi-stepper X rail |
| V-Core 4 IDEX, V-Core 4.1 IDEX | `ratos_hybrid_corexy` with `[dual_carriage]` | All scenarios below, with `safe_distance` 55, 70 and 61.85 |
| The owner's printer | as V-Core 4 IDEX, `safe_distance` 55 | All scenarios below |

With 55 a parked carriage never limits the other one, so the variants with 70 and 61.85 are what exercises that limit. Each model uses its default board, toolboard, drivers and probe from RatOS's printer definition; other hardware combinations are not covered. IDEX scenarios are skipped on machines without a second carriage.

A test-only klippy module runs a script, catches errors, and records a snapshot: toolhead position, axis limits, carriage modes, and commanded and MCU position of every stepper. Batch mode stops at the first G-code error, so refused moves need this wrapper.

| Scenario | Compared |
|---|---|
| Home X, Y, Z, all | Final positions, order of carriages, limits |
| PRIMARY, COPY, MIRROR moves | Every stepper's position |
| T0/T1 switches, both directions, both toolshift branches | Every stepper, modes, offsets |
| 100 T0/T1 cycles | No accumulated drift |
| Moves near both X limits and near `safe_distance` | Same moves accepted, same moves refused |
| Randomized mode and position sequences | Limits equal, except the known difference |
| Unhomed Z-hop, motor off | Homed axes afterwards |
| Bed mesh with synthetic probe data | Mesh matrix |

**Pass criteria:** stepper positions equal within one microstep (0.0125 mm on X and Y at 16 microsteps) and no drift; accept/refuse decisions identical except for the documented stricter range. Every other difference is explained or fixed.

Batch mode takes print time after homing from the wall clock, so step timing is not comparable there. Timing is compared only in runs that set the position with `SET_KINEMATIC_POSITION`.

### Handling a difference or a failing test

No fix without a known root cause:

1. Reproduce the difference with the smallest G-code or input that shows it.
2. Trace it to the line where the two stacks diverge, and write the cause down.
3. Add a test that fails because of that cause, then make one fix.
4. Never widen a tolerance or change a reference to make a test pass. A reference changes only when the new behaviour is an accepted, documented difference (section 5).
5. After three failed fixes for the same problem, stop and reconsider the approach instead of trying a fourth.

### Phase correction

- Load `[phase_correction]` on the port in batch mode, then run the plugin's unit tests and `run_platform.sh`.
- Check that a carriage mode is found for `stepper_x`, `dual_carriage` and `stepper_y` + `stepper_y1`.
- **Expected problem:** with T1 active, the plugin tries "`dual_carriage` PRIMARY + `x` MIRROR" before the opposite combination. Our subclass refuses MIRROR on carriage 0, as RatOS does today, and by reading this aborts the calibration: `_motor_vector()` changes modes outside its inner `try`, so the refusal is not treated as "try the next mode". With T0 active the working combination comes first, so calibration should work. This will be tested and, if confirmed, written up as a separate patch and issue text for the author.

### What offline tests cannot cover

Real endstops and trigger timing across several USB MCUs; Beacon measurements, contact detection and Z homing accuracy; TMC2209 communication; motor direction and wiring; VAOC camera and probe; real timing load on the Raspberry Pi; flashing; heaters; whether phase correction improves anything.

---

## 7. Phase 2 tasks

Work order is fixed: the reference exists before any port code. Every task ends with its check passing, then one commit and a push to `origin`. For each ported module the order is: write the test, see it fail on the unported module, port, see it pass.

### Shared interfaces

- `fork.conf`: shell variables `KLIPPER_TAG`, `KLIPPER_COMMIT`, `RATOS_KLIPPER_COMMIT`, `CONFIGURATOR_COMMIT` (deployment branch), `BEACON_COMMIT`, `KLIPPER_FORK_URL`, `KLIPPER_FORK_BRANCH`, `CONFIGURATOR_FORK_URL`, `CONFIGURATOR_FORK_BRANCH`. Nothing else in the repo repeats these values.
- `build/old/` and `build/new/` (gitignored): each holds `klipper/`, `configurator/`, `beacon/` and `dict/`, with modules linked into `klipper/klippy` the way RatOS links them.
- `tests/klippy_extras/difftest.py`: config section `[difftest]` with `scenario` (JSON list of `{"name", "gcode"}`) and `output`; command `DIFFTEST_RUN`. It runs each step, catches a refused command, and writes one snapshot per step: `name`, `error` (text or null), `position`, `axis_minimum`, `axis_maximum`, `homed_axes`, `carriage_0`, `carriage_1`, and per stepper `commanded` and `mcu`.
- `tests/stack.py`: `run_scenario(stack: str, config: Path, steps: list[dict]) -> list[dict]`, where `stack` is `"old"` or `"new"`.
- `tests/compare.py`: `compare(old: list[dict], new: list[dict], tolerance_steps: int = 1) -> list[str]`; an empty list means equal. Accepted differences are listed by scenario and step name in `tests/accepted.json`, each with a reason.

### Task 1. Workspace

- [ ] Create `fork.conf`, `scripts/lib.sh`, `scripts/setup-env.sh` (Python 3.9 in `.venv/`, Klipper's and RatOS's pinned requirements), `scripts/fetch-upstreams.sh` (fills `build/old` and `build/new`).
- [ ] *Check:* from an empty `build/`, `git rev-parse HEAD` in every tree equals `fork.conf`; numpy, scipy and pygam versions equal the printer's.

### Task 2. Dictionaries and a config that loads

- [ ] Create `scripts/build-dicts.sh`: Octopus, EBB42 and Orbitool O2S from RatOS's `firmware.config`, host MCU from Klipper's Linux target, for both Klipper versions.
- [ ] Create `tests/config/` from the printer's config, without serial paths, logins and saved Beacon model data.
- [ ] Generate the 18 stock configs with RatOS's own templates in a Node 20 container and commit them as `tests/config/<model>-<size>.cfg`. If the generator cannot run on its own, assemble them from the same printer definitions and say so in `RISKS.md`.
- [ ] Try real `beacon.py` with a synthetic dictionary. If it cannot start in batch mode, write the test double `tests/klippy_extras/beacon.py` and record that in `RISKS.md`.
- [ ] *Check:* the unmodified old stack reaches ready with all 19 configs and exits without an error.

### Task 3. Reference from the old stack

- [ ] Create `difftest.py`, `stack.py`, `compare.py`, and the scenarios from section 6 in `tests/scenarios/`.
- [ ] Record `tests/reference/<config>/*.json` for all 19 configs. *Check:* two recordings are identical; `compare()` reports a stepper moved by two steps, a changed limit and a missing refusal (`tests/test_compare.py`).

### Task 4. Klipper fork

- [ ] Create `klipper/patches/0001` to `0006`, `klipper/PROVENANCE.md` (every conflict and its resolution), `scripts/build-klipper-fork.sh`.
- [ ] `tests/test_bed_mesh.py`: `test_same_matrix_as_old_stack`, `test_split_delta_z_0_001_is_accepted`, `test_log_points_false_is_accepted`.
- [ ] *Check:* two rebuilds give the same tree hash; Klipper's `scripts/test_klippy.py` gives the same result as pristine v0.14.0.

### Task 5. Kinematics and IDEX

- [ ] Port `ratos_hybrid_corexy.py` with `class RatOSDualCarriages(idex_modes.DualCarriages)`, and `ratos_dual_carriage_extras.py`, as patches in `configurator/patches/`.
- [ ] `tests/test_idex.py`, on the new stack unless stated:
  - `test_scenarios_match_reference` (all motion scenarios that apply, on all 19 configs)
  - `test_copy_from_t1_primary_makes_carriage_0_primary`
  - `test_copy_on_carriage_0_is_refused` (same message as the old stack)
  - `test_copy_with_x_unhomed_changes_no_mode`
  - `test_limits_match_old_stack_randomized` (fixed seed, at least 1000 states)
  - `test_error_inside_toolchange_then_g28` (modes and limits as on the old stack)
  - `test_home_again_with_t1_active` (carriage order and directions as on the old stack)
  - `test_limits_follow_changed_position_max`
  - `test_dc_endstop_file_matches_old_stack` (`CONFIGURE_DC_ENDSTOP` writes the same file)
  - `test_vaoc_start_and_end_match_reference` (carriage moves only, no camera or probe)
  - `test_hybrid_two_x_motors_match_reference`
- [ ] *Check:* all pass; without the carriage 0 switch, and with a wrong `inverted` sign, the matching tests fail.

### Task 6. Homing and offsets

- [ ] Port `ratos_homing.py` and `named_offsets.py`.
- [ ] `tests/test_homing_offsets.py`: `test_z_is_unhomed_after_hop`, `test_motor_off_resets_offsets_without_error`, `test_named_offset_moves_match_reference`.

### Task 7. Beacon-related modules

- [ ] Port `beacon_true_zero_correction.py`, `beacon_mesh.py`, `ratos.py`.
- [ ] `tests/test_beacon_modules.py`: `test_proximity_z_subtracts_offset_once`, `test_contact_z_equals_old_format`, `test_true_zero_cleared_after_g28_z`, `test_true_zero_kept_after_g28_x`, `test_active_toolhead_detection`.
- [ ] *Check:* all pass with the installed Beacon commit and with the newest one; with `bed_z` in place of `test_z` the first test fails.

### Task 8. Resonance generator and the rest

- [ ] Port `resonance_generator.py`. `tests/test_resonance.py`: `test_same_moves_as_reference`, `test_acceleration_limit_restored`.
- [ ] *Check:* every section of all 19 configs loads on the new stack, and no ready or status handler trips v0.14.0's "reactor pause disabled" guard.

### Task 9. Update pipeline

- [ ] Patch `klipper-fork-migration.sh` and `moonraker.conf`; create `scripts/build-configurator-fork.sh`, which stops if a patched file differs between RatOS's source and deployment branches.
- [ ] `tests/test_migration.sh`, in a disposable directory with local repositories: `origin` at Klipper3d, at Rat-OS and at our fork; local changes present; a second run changes nothing; return to stock. The untouched script must fail the "our fork" case.
- [ ] Read how Moonraker picks up a changed `origin` and `primary_branch`, and write the exact switch-over steps into `UPGRADE.md`, so that new modules never run on old Klipper.

### Task 10. Phase correction

- [ ] Load the plugin on the new stack, run its unit tests and `run_platform.sh`.
- [ ] `tests/test_phase_correction.py`: `test_mode_found_for_each_motor_group_t0_active`, `test_t1_active_behaviour` (records what happens), `test_plugin_loads` on one config of each kinematics type.
- [ ] If T1 fails as expected, write `phase-correction/` with a patch and issue text. Nothing is sent to the author.

### Task 11. Existing test suites

- [ ] Klipper's klippy tests, RatOS's vitest suite in a Node 20 container, the plugin's tests; each on pristine and patched sources, so that existing failures are not blamed on the port.

### Task 12. Documentation, one-command rebuild, forks

- [ ] Create `rebuild.sh` (fetch, build both forks, run all tests), `UPGRADE.md`, `ROLLBACK.md`, `TESTPLAN.md`, `RISKS.md`.
- [ ] *Check:* `rebuild.sh` passes from a clean clone.
- [ ] An independent reviewer with no prior context checks the kinematics, homing and probe patches against the old code.
- [ ] Only then create and push the two forks as decision 2 allows, and write the final report.

**Execution:** one agent works through the tasks in this session, because they build on each other; the independent review in task 12 comes before anything reaches the forks.

### Review focus

Each line is covered by a named test in task 5 (1 to 4) or task 9 (5).

1. A tool change interrupted by an error: carriage modes must stay consistent and the next `G28` must be safe.
2. `position_max` changed by `CONFIGURE_DC_ENDSTOP` or `INCREASE_Y_MAX`: limits must follow the changed values.
3. COPY requested with X unhomed: refused before any mode changes.
4. Second homing with T1 active: the correct carriage moves first, to the correct side.
5. A RatOS update arriving on a migrated printer: must not silently return it to old Klipper with new modules.

---

## 8. What I need from you

**Tools to install:** done. The firmware is now compiled in a Debian 11 container with gcc 8.3.1, the versions RatOS's image has on the printer, so the compiler installed on this computer is no longer used.

Python will be a local environment in this directory. It will use Python 3.9, as the printer does. RatOS's vitest suite wants Node 20 and this machine has 16.20.2; that suite runs in Docker.

**Files from the printer:** done, see section 1.

**Forks the printer will need** (created by the agent after the offline tests, see decision 2):

1. A Klipper fork with one branch and the upstream tags.
2. A RatOS-configurator fork with one deployment branch.

A pinned commit must never disappear from the Klipper fork: RatOS-kalico reports that Moonraker then shows "up to date" forever.

---

## 9. Risks

| Risk | Handling |
|---|---|
| Carriage collision from wrong limits or modes | Reference tests, randomized limit comparison, broken-variant checks; first hardware tests with carriages far apart and a hand on the stop |
| Nozzle hits the bed on the first `G28 Z` or after true zero | Named fields instead of indexes, explicit reset test; the riskiest hardware step |
| Beacon behaves differently in the new homing path | Cannot be proven offline; early and guarded in TESTPLAN.md |
| Old MCU firmware with the new host | Reflash both EBB42 boards, the Octopus and the host MCU in the same session. RatOS has scripts for the host MCU (`configuration/boards/rpi`), but its firmware on this printer was from July 2024, so UPGRADE.md has manual steps for it |
| Mainsail "Recover" buttons reinstall stock Klipper on a migrated printer | Known from RatOS-kalico; warn in UPGRADE.md and ROLLBACK.md |
| Beacon is not pinned, so an ordinary update can bring a version nobody tested with this port | Offline tests run against both the installed `7c71e98` and the newest commit at that time. UPGRADE.md: record the Beacon commit before upgrading, do not update Beacon together with Klipper or before a print, and repeat the guarded `G28 Z` test after each Beacon update. ROLLBACK.md: how to return to the recorded commit |
| Other V-Core 4 variants work offline but were never tried on a machine | RISKS.md says so plainly; the forks are tested only on the owner's printer |
| New RatOS release | Patches fail loudly at build time; the printer follows only your fork |
| Next Klipper release | `corexy_stepper_alloc` is already gone on master; described in the docs |

---

## 10. Decisions

| # | Decision | Outcome |
|---|---|---|
| 1 | How the printer receives the port | Two forks (2026-12-26): Klipper, and the configurator as an overlay on RatOS's built branch |
| 2 | Who creates and pushes the forks | The agent, with the owner's permission (2026-12-26), only after the offline tests pass. Permission covers creating `Obramko/klipper` and `Obramko/RatOS-configurator`, and pushing only branches `ratos-mainline/v2.1.x` and `v2.1.x-mainline-deployment` plus the needed Klipper tags. Since 2026-12-28 it also covers pushing `fix/...` branches to the configurator fork, see [docs/WORKFLOW.md](docs/WORKFLOW.md) |
| 3 | Range after `G28 X` | Strict. Settled from the code and the printer's config: no effect with `safe_distance: 55` |
| 4 | COPY/MIRROR on carriage 0 | Keep refusing. Follows from the brief: `SET_DUAL_CARRIAGE` behaviour stays. Phase correction is calibrated with T0 active |
| 5 | Beacon version | Not pinned: it keeps following upstream, as in stock RatOS (owner's choice, 2026-12-26) |
| 6 | RatOS bugs we find | Record in section 12 during the port. Review them together afterwards; fixes go into separate branches from which a PR to upstream can be opened (owner's choice, 2026-12-26) |
| 7 | MCU dictionaries | Compiled locally, in a Debian 11 container with the same compiler as on the printer |
| 8 | Which configs to test | The printer's real config, copied on 2026-12-26, and all V-Core 4 and 4.1 variants (owner's choice, 2026-12-26) |
| 9 | When to install phase correction | Only after the ported printer has completed its hardware test plan, including the first print (owner's choice, 2026-12-26) |

## 11. Open questions

- The extruders are Orbiter 2.5, but the config uses the value labelled as the Orbiter 2 default. This does not affect the port; worth checking when calibrating.
- `~/klipper/klippy/extras` also contains a link to `linear_movement_vibrations.py` (2023). The config does not load it, so it is left alone.

## 12. RatOS bugs for later

Not part of the port. After it is done, the list is reviewed with the owner. Each accepted fix gets its own branch from the upstream branch it targets, without any port changes, so that it can become a separate PR. The agent may push such branches to the owner's fork. The owner submits every issue and PR, see [docs/WORKFLOW.md](docs/WORKFLOW.md).

| # | Bug | Source | State |
|---|---|---|---|
| 1 | With vanilla Fluidd open, Klipper crashes during startup. Fluidd subscribes to the `ratos` object while Klipper is still connecting to the boards. `get_status()` then reaches `get_printable_max_dimensions()`, which reads `gm_calculate_printable_area.variables` before `_connect` has set it: `AttributeError: 'NoneType' object has no attribute 'variables'` | Reported by the owner with a traceback (Discord, `#fluidd-fork-beta`, 2026-05-13) | Cause known. Calling `get_status()` before `_connect` raises the same error on both stacks, so the port neither causes nor cures it. Not fixed in the upstream branches as of 2026-12-27. The owner's proposed fix: with `none_if_not_valid`, treat a missing macro object as "not calculated yet". `fastconfig.py` raises on purpose in the same situation and stops Klipper next, so the fix covers both files. Workaround: open Fluidd after Klipper has started. Fixed on `fix/ratos-status-before-connect` |
| 2 | `vaoc_led.py` calls `led.setup_helper()`, which does not exist in either Klipper version | Found by reading | Nothing loads the file, so there is no effect today. The `led` object is gone too, so loading fails one line earlier. RatOS unregistered the module in 2024. Removed on `fix/vaoc-led-setup-helper` |
| 3 | `ratos_hybrid_corexy.py` raises `self.error(...)` for more than two X motors, but the class has no `error` | Found by reading | The user sees only "Error loading kinematics 'ratos_hybrid_corexy'" instead of the intended message. Fixed on `fix/hybrid-corexy-config-error` |
| 4 | `_VAOC_MOVE` (`macros/idex/vaoc.cfg`) limits a move with `x <= 2 and y <= 2`, without the absolute value: a drag of more than 2 mm in the positive direction is silently ignored, one in the negative direction is not limited at all | Found by reading, while preparing the commissioning test | Same on both stacks. The web page limits a drag to about 1 mm and normally cannot send 3 mm, so the strict limit does not get in the way. Fixed on `fix/vaoc-move-limit` |
| 5 | After a VAOC Z offset calibration the message about the new offset lacks the toolhead number: `_VAOC_Z_OFFSET_PROBE_SAVE_PROBE_RESULT` prints the undefined variable `t` | Found by reading, seen in the commissioning test | Text only, the saved offset is right. Fixed on `fix/vaoc-z-offset-toolhead-message` |
| 6 | With a fixed VAOC camera and `default_toolhead: 1`, `_VAOC_START` fails with "Move out of range": it puts the right toolhead on the control point, then always activates the left carriage and moves it to the same place | Found while testing bug 5 | Not fixed. Does not affect the owner's printer, which has `default_toolhead: 0` |

On 2026-12-28 the owner decided to fix and report only bug 1. Bugs 2 to 6 are left as they are, see [docs/dropped-fixes](docs/dropped-fixes/README.md).

The fixes are on local branches only; see [docs/STATUS.md](docs/STATUS.md).

The first bug will also appear after the upgrade. If the ported printer crashes at startup with Fluidd open, compare the traceback with this entry before blaming the port.
