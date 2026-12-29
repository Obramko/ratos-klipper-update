# Records what g-code macros send to Moonraker, without a Moonraker.
#
# Loaded as [remotecalls]. Every call becomes a response of the g-code console:
#   REMOTE <method> {"argument": value}
import json


class RemoteCalls:
    def __init__(self, config):
        self.gcode = config.get_printer().lookup_object('gcode')
        webhooks = config.get_printer().lookup_object('webhooks')
        webhooks.call_remote_method = self._call

    def _call(self, method, **kwargs):
        self.gcode.respond_info("REMOTE %s %s" % (
            method, json.dumps(kwargs, sort_keys=True)))


def load_config(config):
    return RemoteCalls(config)
