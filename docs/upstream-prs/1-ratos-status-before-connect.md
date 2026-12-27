# fix(extras): don't raise in get_status() before klippy:connect

With vanilla Fluidd open, Klipper can crash during startup:

    AttributeError: 'NoneType' object has no attribute 'variables'

Fluidd subscribes to all printer objects, and it can do so while Klipper is still connecting to the MCUs. An exception in any `get_status()` at that point is raised in a reactor timer and stops Klipper. Two RatOS modules raise there:

- `ratos`: `get_status()` ends up in `get_printable_max_dimensions()`, which reads the `CALCULATE_PRINTABLE_AREA` macro object before `_connect` has looked it up. With `none_if_not_valid`, this case is now treated as "not calculated yet", so `safe_home_position` is `(None, None)` until it is known. Callers that don't pass `none_if_not_valid` behave exactly as before.
- `fastconfig`: `get_status()` raised a `RuntimeError` until `klippy:connect`. It now returns an empty status instead. Subscribed clients get the full content once Klipper has connected.

The status of both objects after startup is unchanged.

**Testing:** reproduced offline with Klipper in batch mode and a V-Core 4 500 IDEX config, by subscribing to all objects through the `objects/subscribe` endpoint before `klippy:connect`. Klipper stopped with the errors above before the change; with it, startup completes and the client receives the correct `safe_home_position`. Not tested on hardware or with a live Fluidd/Moonraker instance.

Workaround without this fix: open Fluidd after Klipper has started.
