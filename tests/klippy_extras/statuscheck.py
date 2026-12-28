# Encode the status of every object the way Klipper answers its clients.
#
# Klipper v0.14.0 encodes with msgspec when that is installed. msgspec refuses
# types that json accepted, and Klipper shuts down when that happens.
import webhooks


class StatusCheck:
    def __init__(self, config):
        self.printer = config.get_printer()
        gcode = self.printer.lookup_object('gcode')
        gcode.register_command('STATUS_CHECK', self.cmd_STATUS_CHECK)

    def cmd_STATUS_CHECK(self, gcmd):
        eventtime = self.printer.get_reactor().monotonic()
        count, bad = 0, []
        for name, obj in self.printer.lookup_objects():
            if not hasattr(obj, 'get_status'):
                continue
            count += 1
            status = obj.get_status(eventtime)
            try:
                # Like webhooks.QueryStatusHelper: key by key into a dict
                webhooks.json_dumps({key: status.get(key)
                                     for key in list(status.keys())})
            except Exception as e:
                bad.append("%s: %s" % (name, e))
        gcmd.respond_info("%s encoded %d statuses, failed: %s" % (
            webhooks.json_dumps.__module__, count, "; ".join(bad) or "none"))


def load_config(config):
    return StatusCheck(config)
