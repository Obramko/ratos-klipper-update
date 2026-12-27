# Offline comparison helper for klippy batch mode.
#
# Loaded as [difftest] into both the original and the ported stack. It runs a
# list of g-code steps, records the machine state after each one, and replaces
# the parts of Beacon that need real hardware with a fixed simulated bed.
# It must not contain anything that depends on which stack it runs in, except
# where the two Klipper versions keep the same value in different places.
import importlib, json, math, random, traceback
import numpy as np

# Delayed g-code in the RatOS config fires up to two seconds after startup
STARTUP_DELAY = 3.5
HISTORY = 100000.


class SimulatedBeacon:
    """Beacon without hardware, over a bed with a fixed, smooth height map.

    The bed starts tilted and follows the individual Z motors, so that
    Z_TILT_ADJUST has something to correct. Its place depends on the steps
    the motors took, not on what klippy calls Z=0.
    """
    START_GAP = 30.  # between nozzle and bed at power on
    SAMPLE_RATE = 1000.
    TEMPERATURE = 40.
    TILT = (0., .3, -.2)
    OBSTACLE_AT = 20.

    def __init__(self, printer, module):
        self.printer = printer
        self.module = module
        self.contact_offset = .02
        # Something metal held under the coil while the bed comes up: its
        # distance on the scale of the nozzle's gap (0 = level with the tip).
        # It is pushed in when the bed is OBSTACLE_AT mm away.
        self.obstacle = None
        self.response = None
        sim = self
        probe = module.BeaconProbe
        probe._check_mcu_version = lambda self: ""
        probe.streaming_session = (
            lambda self, cb, completion_callback=None, latency=None:
            SimulatedStream(sim, self, cb, completion_callback))
        module.BeaconMCUTempHelper.build_with_nvm = classmethod(
            lambda cls, beacon: None)
        module.BeaconTempModelBuilder.build_with_nvm = (
            lambda self, beacon: None)
        # In batch mode a homing move always runs to its end and reports a
        # trigger there. Let it end where the real probe would trigger.
        homing = importlib.import_module('extras.homing')
        orig_move = homing.HomingMove.homing_move

        def homing_move(self, movepos, speed, probe_pos=False, *args, **kw):
            above = sim.above_trigger(self.endstops[0][0], movepos)
            if above is None:
                return orig_move(self, movepos, speed, probe_pos, *args, **kw)
            # Rename the start, so that the requested end is the trigger point
            shift_z(self.toolhead, above)
            result = orig_move(self, movepos, speed, probe_pos, *args, **kw)
            if probe_pos:
                shift_z(self.toolhead, -above)
                result = result[:2] + [result[2] - above] + result[3:]
            return result

        def shift_z(toolhead, distance):
            toolhead.flush_step_generation()
            pos = list(toolhead.get_position())
            pos[2] += distance
            toolhead.set_position(pos)
        homing.HomingMove.homing_move = homing_move

    def above_trigger(self, endstop, movepos):
        """How far above the end of the move the probe triggers."""
        beacon = getattr(endstop, "beacon", None)
        if beacon is None:
            return None
        x, y, z = movepos[:3]
        if isinstance(endstop, self.module.BeaconContactEndstopWrapper):
            above = self.gap(x, y, z) - self.contact_offset
        else:
            stop = self.trigger_gap(beacon)
            if self.obstacle is not None:
                start = self.printer.lookup_object("toolhead").get_position()
                stop = min(self.OBSTACLE_AT, self.gap(*start[:3]))
            above = (self.gap(x + beacon.x_offset, y + beacon.y_offset, z)
                     - stop)
        if above > 0.:
            raise self.printer.command_error(
                "No trigger on probe after full movement")
        return above

    def trigger_gap(self, beacon):
        """The gap where Beacon's current model sees trigger_distance."""
        low, high = 0., 10.
        while high - low > 1e-9:
            middle = .5 * (low + high)
            freq = self.frequency(beacon, middle)
            if (beacon.freq_to_dist(freq, self.TEMPERATURE)
                    < beacon.trigger_distance):
                low = middle
            else:
                high = middle
        return low

    def gap(self, x, y, z):
        """Real distance from the nozzle to the bed when klippy is at x,y,z."""
        height = .1 * math.sin(x / 97.) * math.cos(y / 83.)
        z_tilt = self.printer.lookup_object("z_tilt")
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        motors = [s for s in kin.get_steppers()
                  if s.get_name().startswith("stepper_z")]
        z0, z1, z2 = [m.get_commanded_position() + m._mcu_position_offset
                      + tilt for m, tilt in zip(motors, self.TILT)]
        # Plane through the three motor positions (barycentric coordinates)
        (x0, y0), (x1, y1), (x2, y2) = z_tilt.z_positions
        det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        w0 = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / det
        w1 = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / det
        plane = w0 * z0 + w1 * z1 + (1. - w0 - w1) * z2
        return (self.START_GAP + plane - height
                + z - motors[0].get_commanded_position())

    def frequency(self, beacon, dist):
        """The coil's response: the printer's original calibration, extended
        in straight lines beyond its range. Later calibrations measure it."""
        if self.response is None:
            model = beacon.models[beacon.default_model_name]
            dists = np.linspace(model.min_z, model.max_z, 2000)
            self.response = dists, np.array(
                [1. / model.dist_to_freq_raw(d) for d in dists[:-1]]
                + [1. / model.dist_to_freq_raw(dists[-1] - 1e-6)])
        dists, periods = self.response
        if dist < dists[0]:
            slope = (periods[1] - periods[0]) / (dists[1] - dists[0])
            return 1. / (periods[0] + slope * (dist - dists[0]))
        if dist > dists[-1]:
            slope = (periods[-2] - periods[-3]) / (dists[-2] - dists[-3])
            return 1. / (periods[-1] + slope * (dist - dists[-1]))
        return float(1. / np.interp(dist, dists, periods))

    def sample(self, beacon, time):
        pos = list(beacon._get_position_at_time(time))
        x, y = pos[0] + beacon.x_offset, pos[1] + beacon.y_offset
        gap = self.gap(x, y, pos[2])
        if self.obstacle is not None and gap < self.OBSTACLE_AT + .5:
            gap = min(gap, self.obstacle)
        freq = self.frequency(beacon, gap)
        dist = beacon.freq_to_dist(freq, self.TEMPERATURE)
        count = beacon.freq_to_count(freq)
        sample = {"temp": self.TEMPERATURE, "time": time, "pos": pos,
                  "clock": beacon._mcu.print_time_to_clock(time),
                  "data": count, "data_smooth": count, "freq": freq,
                  "dist": dist}
        beacon.last_received_sample = dict(sample)
        return sample


class SimulatedStream:
    """Delivers samples for the time a real streaming session would cover."""
    def __init__(self, sim, beacon, callback, completion_callback):
        self.sim, self.beacon = sim, beacon
        self.callback = callback
        self.completion_callback = completion_callback
        self.time = self._now()
        self.active = True

    def _now(self):
        toolhead = self.beacon.printer.lookup_object("toolhead")
        time = toolhead.get_last_move_time()
        toolhead.flush_step_generation()
        return time

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stop()

    def _deliver(self, end):
        while self.active and self.time < end:
            try:
                self.callback(self.sim.sample(self.beacon, self.time))
            except self.sim.module.StopStreaming:
                self.active = False
            self.time += 1. / self.sim.SAMPLE_RATE

    def wait(self):
        # The toolhead stands still from here on
        self._deliver(max(self._now(), self.time) + 1000.)
        self.stop()

    def stop(self):
        self._deliver(self._now())
        self.active = False
        if self.completion_callback is not None:
            callback, self.completion_callback = self.completion_callback, None
            callback()


class DiffTest:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        with open(config.get('scenario')) as f:
            self.scenario = json.load(f)
        self.output = config.get('output')
        self.gcode = self.printer.lookup_object('gcode')
        self.gcode.register_command('DIFFTEST_RUN', self.cmd_DIFFTEST_RUN)
        self.responses = []
        self.last_mcu = {}
        self.gcode.register_output_handler(self.responses.append)
        # Keep the whole step history: long moves are inspected afterwards
        for name in ('toolhead', 'extras.motion_queuing'):
            try:
                module = importlib.import_module(name)
            except ImportError:
                continue
            if hasattr(module, 'MOVE_HISTORY_EXPIRE'):
                module.MOVE_HISTORY_EXPIRE = HISTORY
        self.beacon = None
        if config.has_section('beacon'):
            module = importlib.import_module('extras.beacon')
            self.beacon = SimulatedBeacon(self.printer, module)

        self.printer.register_event_handler('klippy:ready', self._ready)

    def _ready(self):
        # Sensors never report offline; pretend filament is loaded
        for name, sensor in self.printer.lookup_objects():
            helper = getattr(sensor, 'runout_helper', None)
            if helper is not None:
                helper.filament_present = True

    def _steppers(self):
        kin = self.printer.lookup_object('toolhead').get_kinematics()
        steppers = {s.get_name(): s for s in kin.get_steppers()}
        for name in ('extruder', 'extruder1'):
            extruder = self.printer.lookup_object(name, None)
            if extruder is not None:
                steppers[name] = extruder.extruder_stepper.stepper
        return steppers

    def snapshot(self, name, error):
        toolhead = self.printer.lookup_object('toolhead')
        # A pause separates the steps of this snapshot from the next ones
        toolhead.dwell(.2)
        toolhead.wait_moves()
        toolhead.flush_step_generation()
        eventtime = self.reactor.monotonic()
        kin = toolhead.get_kinematics()
        status = kin.get_status(eventtime)
        gcode_move = self.printer.lookup_object('gcode_move')
        dc = self.printer.lookup_object('dual_carriage', None)
        dc_status = dc.get_status(eventtime) if dc is not None else {}
        steppers = {}
        for sname, stepper in self._steppers().items():
            steppers[sname] = {'commanded': stepper.get_commanded_position(),
                               'mcu': stepper.get_mcu_position(),
                               'travel': self._travel(sname, stepper)}
        return {
            'name': name, 'error': error,
            'position': list(toolhead.get_position())[:4],
            'gcode_position': list(gcode_move.get_status(
                eventtime)['gcode_position'])[:4],
            'homed_axes': status['homed_axes'],
            'axis_minimum': list(status['axis_minimum'])[:3],
            'axis_maximum': list(status['axis_maximum'])[:3],
            'limits': [list(l) for l in kin.limits],
            'carriage_0': dc_status.get('carriage_0'),
            'carriage_1': dc_status.get('carriage_1'),
            'active_extruder': toolhead.get_extruder().get_name(),
            'steppers': steppers,
            'gap': self.beacon and self.beacon.gap(*toolhead.get_position()[:3]),
        }

    def _travel(self, name, stepper):
        # Total number of steps taken in both directions since the last call.
        # Finds detours that end in the right place.
        mcu = stepper.get_mcu()
        toolhead = self.printer.lookup_object('toolhead')
        end = mcu.print_time_to_clock(toolhead.get_last_move_time() - .1)
        start = self.last_mcu.get(name, 0)
        self.last_mcu[name] = end
        total = 0
        while 1:
            data, count = stepper.dump_steps(4096, start, end)
            total += sum(abs(data[i].step_count) for i in range(count))
            if count < 4096:
                return total
            # Entries are returned newest first
            end = data[count - 1].first_clock

    def cmd_DIFFTEST_RUN(self, gcmd):
        try:
            self._run()
        except Exception:
            # klippy's log writer may not get to it before exit
            traceback.print_exc()
            raise

    def _run(self):
        # Let startup macros finish first; they need the g-code mutex
        mutex = self.gcode.get_mutex()
        mutex.unlock()
        self.reactor.pause(self.reactor.monotonic() + STARTUP_DELAY)
        mutex.lock()
        # With file input klippy exits after a failed command, and SAVE_CONFIG
        # restarts it. Both are part of the scenarios, so keep going until the
        # end of the file.
        request_exit = self.printer.request_exit
        self.printer.request_exit = (
            lambda result: request_exit(result) if result == 'exit' else None)
        results = [self.snapshot('startup', None)]
        for step in self.scenario:
            error = None
            # RatOS spreads its contact points at random
            random.seed(1)
            np.random.seed(1)
            del self.responses[:]
            try:
                if 'call' in step:
                    self._call(step['call'])
                else:
                    self.gcode.run_script_from_command(step['gcode'])
            except self.printer.command_error as e:
                error = str(e)
            result = self.snapshot(step['name'], error)
            result['responses'] = list(self.responses)
            for obj in step.get('status', []):
                result.setdefault('status', {})[obj] = self._status(obj)
            results.append(result)
        with open(self.output, 'w') as f:
            json.dump(results, f, indent=1, sort_keys=True, default=str)

    def _status(self, name):
        obj = self.printer.lookup_object(name)
        return obj.get_status(self.reactor.monotonic())

    def _call(self, name):
        # Printer events that g-code cannot trigger offline
        if name == 'motor_off':
            stepper_enable = self.printer.lookup_object('stepper_enable')
            stepper_enable.motor_off()
        elif name.startswith('obstacle '):
            value = name.split()[1]
            self.beacon.obstacle = None if value == 'off' else float(value)
        else:
            raise self.printer.command_error("unknown call %s" % (name,))


def load_config(config):
    return DiffTest(config)
