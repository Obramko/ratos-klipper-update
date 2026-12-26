"""Offline access to the phase correction plugin's carriage logic.

PC_FIND_MODES goes through the plugin's own calibration steps up to the first
measurement of every motor group: find the carriage mode in which the group
turns alone, move the carriages there, and bring everything back at the end.
Only the measurement itself is left out; it needs an accelerometer.
"""
import json
import sys


class PhaseCorrectionProbe:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.printer.lookup_object("gcode").register_command(
            "PC_FIND_MODES", self.cmd_PC_FIND_MODES)

    def cmd_PC_FIND_MODES(self, gcmd):
        plugin = self.printer.lookup_object("phase_correction")
        package = type(plugin).__module__
        measure = sys.modules[package + ".measure"]
        runner = measure.Runner(plugin, gcmd)
        # The motor angles come from the drivers, which do not exist offline.
        # The plugin's own tests set them the same way.
        for stepper in plugin.steppers.values():
            stepper.debug_ref = (0, 0)
        runner._sample_rate = lambda motor: 3200.
        toolhead = self.printer.lookup_object("toolhead")
        dual_carriage = self.printer.lookup_object("dual_carriage", None)
        runner.check_ready()
        found = {}
        try:
            runner.begin()
            for name, motor in runner.motors.items():
                runner.enter(motor)
                entry = {"direction": [float(x) for x in motor.u],
                         "center": [float(x) for x in motor.center]}
                if motor.setup is not None:
                    entry["mode"] = package_label(package, motor.setup)
                    entry["status"] = dual_carriage.get_status()
                    entry["targets"] = motor.targets
                    position = toolhead.get_position()
                    entry["carriages"] = {
                        n: rail.get_axis_position(position)
                        for n, rail in dual_carriage.dc_rails.items()}
                found[name] = entry
        finally:
            runner.end()
        gcmd.respond_raw("PC_FOUND " + json.dumps(found, default=str))


def package_label(package, setup):
    return sys.modules[package + ".idex"].label(setup)


def load_config(config):
    return PhaseCorrectionProbe(config)
