# fix(vaoc): remove the unused vaoc_led klippy module

`configuration/klippy/vaoc_led.py` is a leftover that can no longer be loaded, so this PR removes it.

**Background**
- The module was added in 50d8604f (2024-09-09) as a neopixel variant with adjustable timings.
- 68bd54ad (2024-09-24) unregistered it as experimental. It has not been registered as a Klipper extension since.
- No template, config or macro uses a `[vaoc_led]` section. The VAOC light is configured as a stock `[neopixel vaoc_led]`, which is not affected.

**Why it is broken**

The module needs Klipper's `led` object and its `setup_helper()` method. Klipper removed both in 3358295de (2024-08-16). With the Klipper version RatOS pins, a `[vaoc_led]` section fails with `Unable to load module 'led'`.

**Testing**

Tested offline with Klipper in batch mode on a V-Core 4 IDEX config, not on hardware:
- The config starts, and the VAOC light macros and `SET_LED LED=vaoc_led` run without errors.
- With the file gone, a `[vaoc_led]` section is reported as "not a valid config section".

If you would rather keep the module, using `led.LEDHelper` directly, as `neopixel.py` does, makes it load again. It would also have to be registered again.
