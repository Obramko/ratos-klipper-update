# fix(kinematics): report a config error for more than two motors on a hybrid corexy X rail

`ratos_hybrid_corexy` supports one or two motors on the X and `dual_carriage` rails and is meant to reject a third one with "Unexpected stepper configuration". The check calls `self.error(...)`, but the class has no `error` attribute, so it raises an `AttributeError` instead. Klipper catches that and only shows:

    Error loading kinematics 'ratos_hybrid_corexy'

This PR uses `config.error(...)` in all four places, so the intended message reaches the user. Valid configurations are not affected.

**Testing**

Tested offline with Klipper in batch mode, using a V-Core 4 IDEX 500 config. Not tested on a printer.

- A third motor on `stepper_x` or `dual_carriage`, with `inverted` set to true and to false: all four cases failed with the `AttributeError` before and now report "Unexpected stepper configuration".
- Homing, moves, tool changes, copy and mirror mode give the same stepper positions as before, with one motor per rail and with a second motor on either rail.
