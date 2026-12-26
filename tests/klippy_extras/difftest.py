# Offline comparison helper for klippy batch mode.
#
# Loaded as [difftest] into both the original and the ported stack. It runs a
# list of g-code steps, records the machine state after each one, and replaces
# the parts of Beacon that need real hardware with a fixed simulated bed.
# It must not contain anything that depends on which stack it runs in, except
# where the two Klipper versions keep the same value in different places.
import importlib, json, logging, math

# Delayed g-code in the RatOS config fires up to two seconds after startup
STARTUP_DELAY = 3.5
HISTORY = 100000.


class SimulatedBeacon:
    """Beacon without hardware: a rigid bed with a fixed, smooth height map."""
    SAMPLE_RATE = 1000.
    TEMPERATURE = 40.

    def __init__(self, printer, module):
        self.printer = printer
        self.module = module
        self.contact_height = 0.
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
        contact = module.BeaconContactEndstopWrapper
        orig_start, orig_wait = contact.home_start, contact.home_wait

        def home_start(self, print_time, *args, **kwargs):
            self._sim_start = print_time
            return orig_start(self, print_time, *args, **kwargs)

        def home_wait(self, home_end_time):
            orig_wait(self, home_end_time)
            return sim.contact_time(self.beacon, self._sim_start,
                                    home_end_time)
        contact.home_start, contact.home_wait = home_start, home_wait

    def bed(self, x, y):
        return .1 * math.sin(x / 97.) * math.cos(y / 83.)

    def contact_time(self, beacon, start, end):
        def above(t):
            x, y, z = beacon._get_position_at_time(t)[:3]
            return z - self.contact_height - self.bed(x, y) > 0.
        if above(end) or not above(start):
            return 0.
        for i in range(60):
            mid = .5 * (start + end)
            if above(mid):
                start = mid
            else:
                end = mid
        return end

    def sample(self, beacon, time):
        pos = list(beacon._get_position_at_time(time))
        x, y = pos[0] + beacon.x_offset, pos[1] + beacon.y_offset
        dist = pos[2] - self.bed(x, y)
        model = beacon.model
        freq = 0.
        if model is None:
            dist = None
        elif dist > model.max_z:
            dist, freq = float("inf"), 1. / model.poly.domain[1]
        elif dist < model.min_z:
            dist, freq = float("-inf"), 1. / model.poly.domain[0]
        else:
            freq = beacon.dist_to_freq(dist, self.TEMPERATURE)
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
        # Let startup macros finish first; they need the g-code mutex
        mutex = self.gcode.get_mutex()
        mutex.unlock()
        self.reactor.pause(self.reactor.monotonic() + STARTUP_DELAY)
        mutex.lock()
        results = [self.snapshot('startup', None)]
        for step in self.scenario:
            error = None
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
        else:
            raise self.printer.command_error("unknown call %s" % (name,))


def load_config(config):
    return DiffTest(config)
