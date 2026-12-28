# RatOS 2.1.x on Klipper v0.14.0

Patches and scripts that move RatOS 2.1.3 from its Klipper v0.12.0-402 to Klipper v0.14.0, made for a RatRig V-Core 4 500 IDEX. The reason is [klipper-phase-correction](https://github.com/tetsu97/klipper-phase-correction), which needs a newer Klipper.

**Checked offline only. No printer has run it yet.** See [RISKS.md](RISKS.md).

| For the printer | |
|---|---|
| [UPGRADE.md](UPGRADE.md) | Steps on the printer, including flashing and phase correction |
| [TESTPLAN.md](TESTPLAN.md) | Hardware tests, from safest to riskiest |
| [ROLLBACK.md](ROLLBACK.md) | Back to stock RatOS from any step |
| [RISKS.md](RISKS.md) | What is not verified, and accepted differences |

| What is in here | |
|---|---|
| [fork.conf](fork.conf) | Every pinned version and fork name |
| `klipper/patches` | RatOS's six Klipper commits, re-applied to v0.14.0, and one safety check ([where they come from](klipper/PROVENANCE.md)) |
| `configurator/patches` | Nine patches for RatOS's Klipper modules and update scripts |
| `phase-correction` | A fix and issue text for the plugin's author |
| `scripts`, `tests` | Build scripts and offline checks |
| [docs/STATUS.md](docs/STATUS.md) | What is going on now, and open decisions |
| [docs/WORKFLOW.md](docs/WORKFLOW.md) | How changes are made and offered to RatOS |
| [PLAN.md](PLAN.md) | The audit, the decisions, RatOS bugs found on the way |

The forked repositories themselves are not stored here, only how to derive them.

## Rebuild and test

Needs `git`, `docker` and [`uv`](https://docs.astral.sh/uv/). Everything stays inside this directory, apart from Docker images. Nothing is pushed.

```bash
./rebuild.sh
```

```bash
tests/run_all.sh
```

The same with another Beacon version:

```bash
tests/run_all.sh 3ccd2e6ef943406d1819cf9aaeedeec1fe78030c
```

The comparison runs the same G-code on the old and the new stack and compares every stepper's position after each command. The first run records the old stack in `build/reference`.

`tests/test_commissioning.py` takes three V-Core 4 IDEX configs through [Rat Rig's commissioning guide](https://wiki.ratrig.com/products/v-core-4-1/commissioning-guide/idex/02-sanity-check), from the first jog to the first prints. Every restart in the guide is a new Klipper process that starts from the files the previous one saved. The steps are in `tests/commissioning.py`.
