# fix(vaoc): show the toolhead number in the z-offset message

During VAOC z-offset calibration, the message printed after probing the
secondary toolhead does not say which toolhead it is about:

    RatOS | VAOC: T offset set: Z -0.035000

`_VAOC_Z_OFFSET_PROBE_SAVE_PROBE_RESULT` formats the message with `t`, which is
not defined in that macro, so it renders as an empty string. This PR uses
`toolhead`, which the macro already derives from the IDEX mode:

    RatOS | VAOC: T1 offset set: Z -0.035000

Only the text changes. The saved offset was already correct.

Tested by running the calibration macros offline in Klipper's batch mode with a
simulated z-offset probe, with `default_toolhead` set to 0 and to 1. The number
matches the summary printed by `_VAOC_ECHO_Z_OFFSET`, and the saved variables
are the same before and after the change. Not tested on a printer.
