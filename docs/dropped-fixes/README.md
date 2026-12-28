# RatOS bugs that are not being fixed

Found during the port. The owner decided on 2026-12-28 to leave them: they are in neither the port nor a report to RatOS. The research is kept here in case one of them starts to matter.

Each fix was written and tested offline, except number 6. The patches apply to RatOS-configurator `v2.1.x-development` at `9a820c03`. The `.md` files are pull request texts from before the [workflow](../WORKFLOW.md); they lack the section on the use of AI. The tests are `tests/ratos_bugs/test_bug2.py` to `test_bug5.py`.

| # | What happens | Fix | More |
|---|---|---|---|
| 2 | `vaoc_led.py` cannot be loaded. Nothing loads it, so nobody notices | Remove the file. Or repair it: [2-alternative-repair.patch](2-alternative-repair.patch) makes it load again, but it would also have to be registered | [text](2-vaoc-led-setup-helper.md), [patch](2-vaoc-led-setup-helper.patch) |
| 3 | A third motor on X or `dual_carriage` gives "Error loading kinematics" instead of "Unexpected stepper configuration". The `AttributeError` behind it is only in the log | `self.error` becomes `config.error` in four places | [text](3-hybrid-corexy-config-error.md), [patch](3-hybrid-corexy-config-error.patch) |
| 4 | `_VAOC_MOVE` refuses moves over 2 mm only in the positive direction | Compare absolute values | [text](4-vaoc-move-limit.md), [patch](4-vaoc-move-limit.patch) |
| 5 | After a VAOC Z calibration the console says "T offset set" without the toolhead number. The saved offset is right | Use `toolhead` instead of the undefined `t` | [text](5-vaoc-z-offset-toolhead-message.md), [patch](5-vaoc-z-offset-toolhead-message.patch) |
| 6 | With a fixed VAOC camera and `default_toolhead: 1`, `_VAOC_START` stops with "Move out of range" | None written | [PLAN.md](../../PLAN.md), section 12 |

Two more findings about bug 4, both from reading the code:

- Moves over the limit are ignored without a message. A console message would be the safest improvement; cutting the move to 2 mm would stop the nozzle somewhere else than the user dragged it.
- Zooming out with the wheel during a drag can make the VAOC page send more than 3 mm. The fix would stop such a move in both directions.

Bug 5 can be reproduced from the console without the VAOC page: `G28`, `_VAOC_START`, `_VAOC_CALIBRATE_Z_OFFSET`, `_VAOC_END`. Run offline on unmodified RatOS with the owner's config, it printed "T offset set". It is a real calibration and overwrites the saved Z offset.
