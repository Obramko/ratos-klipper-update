# 🧭 Using the new features

**English** · [Українська](USAGE.uk.md)

What this project adds to RatOS and how to use it. Everything else works as in RatOS. Not upgraded yet? Start with [UPGRADE.md](UPGRADE.md).

| Feature | What you have to do |
|---|---|
| 🧵 [Spoolman with two toolheads](#-spoolman-with-two-toolheads) | Copy macros into `printer.cfg`, add a section to `moonraker.conf` |
| 🪝 [Your own G-code on a tool change](#-your-own-g-code-on-a-tool-change) | Write a macro |
| 👥 [IDEX in Fluidd](#-idex-in-fluidd) | Install our Fluidd |
| 💻 [Another web interface](#-another-web-interface) | One command |
| 🔑 [VAOC and Realtime Analysis with a login](#-vaoc-and-realtime-analysis-with-a-login) | Nothing |

## 🧵 Spoolman with two toolheads

Each toolhead gets its own spool, and a tool change switches to it. In copy and mirror mode both spools are charged.

> [!NOTE]
> This and the next feature came with the build of 30 December 2026. If you installed the fork before that, update the configurator and Fluidd first. On a printer, only switching the spool with the toolhead has been tested so far; the rest only offline.

You need a working `[spoolman]` section in `moonraker.conf` ([Moonraker's guide](https://moonraker.readthedocs.io/en/latest/configuration/#spoolman)).

1. **Copy this into `printer.cfg`**, below `[include RatOS.cfg]`. If you already have some of these macros, for example from Fluidd's guide, remove the old ones.

```ini
# Spoolman with two toolheads
[gcode_macro T0]
variable_spool_id: None

[gcode_macro T1]
variable_spool_id: None

# From Moonraker's documentation
[gcode_macro SET_ACTIVE_SPOOL]
gcode:
  {% if params.ID %}
    {% set id = params.ID|int %}
    {action_call_remote_method("spoolman_set_active_spool", spool_id=id)}
  {% else %}
    {action_respond_info("Parameter 'ID' is required")}
  {% endif %}

[gcode_macro CLEAR_ACTIVE_SPOOL]
gcode:
  {action_call_remote_method("spoolman_set_active_spool", spool_id=None)}

# From Fluidd's documentation: remember the spools over a restart
[delayed_gcode RESTORE_SELECTED_SPOOLS]
initial_duration: 0.1
gcode:
  {% set svv = printer.save_variables.variables %}
  {% for object in printer %}
    {% if object.startswith('gcode_macro ') and printer[object].spool_id is defined %}
      {% set macro = object.replace('gcode_macro ', '') %}
      {% set var = (macro + '__SPOOL_ID')|lower %}
      {% if svv[var] is defined %}
        SET_GCODE_VARIABLE MACRO={macro} VARIABLE=spool_id VALUE={svv[var]}
      {% endif %}
    {% endif %}
  {% endfor %}

# RatOS calls this after every change of toolhead
[gcode_macro _USER_AFTER_TOOLCHANGE]
gcode:
  {% set spool = printer["gcode_macro T%s" % params.TOOLHEAD].spool_id %}
  {% if spool %}
    SET_ACTIVE_SPOOL ID={spool}
  {% else %}
    CLEAR_ACTIVE_SPOOL
  {% endif %}

# A print that starts with the toolhead that is already active changes nothing,
# so set its spool here. Add the line to your own _USER_START_PRINT if you have one
[gcode_macro _USER_START_PRINT]
gcode:
  _USER_AFTER_TOOLCHANGE TOOLHEAD={0 if printer.toolhead.extruder == 'extruder' else 1}
```

2. **Restart Klipper.**
3. **Add an empty section to `moonraker.conf`** and restart Moonraker. It counts the second spool in copy and mirror mode.

```ini
[spoolman_idex]
```

4. **Choose a spool for T0 and for T1** in Fluidd's Spoolman card. The choice survives a restart. Check both, even if something is chosen already: an old choice may come back. The official Fluidd's dialog before a print does not change the toolheads' spools.

Good to know:

- **Before a print** our Fluidd shows the spools of both toolheads, and you can change them there. It warns when a spool has another material, has less filament than the whole print needs, or is missing. You can print anyway.
- **The toolhead's spool wins.** It replaces an active spool that was set in any other way.
- **With the official Fluidd** switch off "Show spool selection dialog on print start" in its settings. That dialog sets only the active spool, and the print would use another one.
- **No spool on a toolhead?** Then its filament is not counted.
- **New spool in the middle of a print:** choose it for its toolhead in the same card.
- **Weights from before may be wrong.** Until now copy and mirror prints were counted for one spool only, and two-colour prints all for one. Weigh the spools you used that way and correct them in Spoolman while the printer is idle.

How it works and why: [docs/spoolman.md](docs/spoolman.md).

## 🪝 Your own G-code on a tool change

IDEX only. RatOS now calls `_USER_AFTER_TOOLCHANGE` whenever a toolhead's extruder is activated: by `T0` and `T1`, at a resume, in copy and mirror mode, and when you load filament. `TOOLHEAD` is 0 or 1. Put this into `printer.cfg`:

```ini
[gcode_macro _USER_AFTER_TOOLCHANGE]
gcode:
  RESPOND MSG="Toolhead {params.TOOLHEAD} is active"
```

- **Don't move the toolhead or feed filament in it.** It can run in the middle of a RatOS macro.
- **There is only one such macro.** If you use Spoolman, add your lines to the one above.
- **It can run twice** for the same toolhead.

## 👥 IDEX in Fluidd

These come with our Fluidd. Install it with `ratos frontend fluidd`.

- **Mode buttons:** single, copy, mirror and park. The current mode is highlighted.
- **Load and Unload** ask for the toolhead and the temperature. They don't work in copy and mirror mode; switch to single first.
- **Extruder card:** heat, extrude and retract with either toolhead, without a tool change. Extruding waits until every hotend that will move is hot.
- **Filament check:** if the loaded type differs from the sliced one, Fluidd asks before it prints. It compares types, not colours, and only for prints started in Fluidd.

The full list is in [docs/fluidd-port.md](docs/fluidd-port.md).

## 💻 Another web interface

Run one of these over SSH, but not during a print, because Moonraker restarts:

| Command | What you get |
|---|---|
| `ratos frontend fluidd` | Our Fluidd, with the RatOS features |
| `ratos frontend fluidd-vanilla` | The official Fluidd |
| `ratos frontend fluidd-experimental` | RatOS's Fluidd from 2024 |
| `ratos frontend mainsail` | Mainsail |

If the browser still shows the old version of Fluidd, press RELOAD in the message "New content available". Your Fluidd settings are saved to a file first; how to restore them is in [docs/cli-fluidd.md](docs/cli-fluidd.md#going-back-to-older-settings).

## 🔑 VAOC and Realtime Analysis with a login

With `force_logins: True` in Moonraker the configurator uses the login you have in Fluidd. If you are not logged in there, it asks for your Moonraker user and password.
