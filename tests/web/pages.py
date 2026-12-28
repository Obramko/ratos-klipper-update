"""Open every page of the running configurator in Chromium. Used by run_app.sh.

Moonraker is replaced inside the browser by an empty database and an idle
printer. What is checked is that all files of the build load, that no script
fails and that the pages show their content.
"""
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"
PAGES = ["", "/wizard", "/analysis", "/analysis/macros", "/analysis/macros/new",
         "/calibration", "/motion", "/toolhead", "/update-logs"]
TOTALS = {"total_jobs": 0, "total_time": 0, "total_print_time": 0,
          "total_filament_used": 0, "longest_job": 0, "longest_print": 0}
STATUS = {"print_stats": {"state": "standby"}, "webhooks": {"state": "ready"},
          "configfile": {"settings": {"extruder": {"nozzle_diameter": 0.4},
                                      "extruder1": {"nozzle_diameter": 0.4}}},
          "gcode_macro T0": {"active": True}, "gcode_macro T1": {"active": False},
          "gcode_macro _VAOC": {"is_started": False},
          "motion_report": {"live_position": [0, 0, 0, 0]},
          "gcode_move": {"gcode_position": [0, 0, 0, 0], "position": [0, 0, 0, 0]},
          "toolhead": {"position": [0, 0, 0, 0], "homed_axes": ""}}
# These need the toolheads that the wizard stores in Moonraker's database.
# Without them RatOS's own build shows its error page, or nothing, as well.
NEED_TOOLHEADS = {"/analysis", "/toolhead"}
database = {}


def http_database(route):
    request = route.request
    key = re.search(r"key=([^&]+)", request.url)
    if request.method == "POST":
        body = json.loads(request.post_data)
        database[body["key"]] = body["value"]
        value = body["value"]
    elif key and key[1] not in database:
        return route.fulfill(status=404, json={"error": {"code": 404, "message": "not found"}})
    else:
        value = database.get(key[1]) if key else database
    route.fulfill(json={"result": {"namespace": "RatOS", "key": key and key[1], "value": value}})


def websocket(ws):
    def answer(message):
        call = json.loads(message)
        params = call.get("params") or {}
        status = {name: STATUS.get(name, {}) for name in params.get("objects", {})}
        reply = {"jsonrpc": "2.0", "id": call.get("id")}
        if call["method"] == "server.database.get_item" and params.get("key") not in database:
            reply["error"] = {"code": 404, "message": "Key '%s' in namespace 'RatOS' not found" % params.get("key")}
        else:
            reply["result"] = {
                "server.database.get_item": lambda: {**params, "value": database[params["key"]]},
                "server.database.post_item": lambda: database.update({params["key"]: params["value"]}) or params,
                "server.info": lambda: {"klippy_connected": True, "klippy_state": "ready"},
                "server.history.totals": lambda: {"job_totals": TOTALS},
                "server.history.list": lambda: {"count": 0, "jobs": []},
                "printer.objects.query": lambda: {"eventtime": 0, "status": status},
                "printer.objects.subscribe": lambda: {"eventtime": 0, "status": status},
            }.get(call["method"], dict)()
        ws.send(json.dumps(reply))
    ws.on_message(answer)


failed = False
with sync_playwright() as p:
    browser = p.chromium.launch()
    for path in PAGES:
        page = browser.new_page()
        errors, files = [], []
        page.route(re.compile(r"/server/database/item"), http_database)
        page.route_web_socket(re.compile(r"/websocket$"), websocket)
        page.on("pageerror", lambda e: errors.append("script error: %s" % str(e)[:300]))
        page.on("response", lambda r: (files if r.ok or r.status in (304, 307, 308) or "/server/database/" in r.url else errors).append(
            "%d %s" % (r.status, r.url)))
        page.goto(BASE + "/configure" + path, wait_until="load")
        page.wait_for_timeout(4000)
        text = re.sub(r"\s+", " ", page.inner_text("div.flex-1")).strip()
        broken = not text or "support channel on discord" in text
        if broken and path not in NEED_TOOLHEADS:
            errors.append("the page is %s" % ("RatOS's error page" if text else "empty"))
        print("%-7s /configure%-22s %3d files  %s" % (
            "FAILED" if errors else "starts" if broken else "ok", path, len(files), text[-90:]))
        for error in errors:
            print("        " + error)
        failed |= bool(errors)
        if len(sys.argv) > 1:
            page.screenshot(path=str(Path(sys.argv[1]) / ("page%s.png" % path.replace("/", "-"))))
        page.close()
    browser.close()
sys.exit(failed)
