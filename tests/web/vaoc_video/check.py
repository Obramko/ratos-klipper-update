"""Does the camera stop sending when its viewer is gone? Used by test_vaoc_video.sh.

Runs in the network of the camera's container and counts the UDP packets that
leave it. Each step only counts what it added to the steps before.
"""
import functools
import http.server
import sys
import threading
import time
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:3000/"
failed = False
left_behind = 0


class Server(http.server.SimpleHTTPRequestHandler):
    """The page, and the camera behind the same address, like nginx on the printer"""
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/webrtc", body) as reply:
                code, answer = reply.status, reply.read()
        except urllib.error.HTTPError as error:
            code, answer = error.code, error.read()
        self.send_response(code)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)


def packets():
    names, values = [line.split() for line in open("/proc/net/snmp") if line.startswith("Udp:")]
    return int(values[names.index("OutDatagrams")])


def expect(streaming, step):
    global failed, left_behind
    time.sleep(2)
    before = packets()
    time.sleep(2)
    rate = (packets() - before) / 2 - left_behind
    if not streaming:
        left_behind += rate
    good = (rate > 20) == streaming
    failed |= not good
    print("%s  %s: %.0f packets/s" % ("ok    " if good else "FAILED", step, rate), flush=True)


def view(address=URL):
    page = context.new_page()
    page.goto(address)
    connected(page)
    return page


def connected(page):
    page.wait_for_function("document.getElementById('state')?.textContent == 'connected'", timeout=15000)


server = http.server.ThreadingHTTPServer(("127.0.0.1", 3000), functools.partial(Server, directory=sys.argv[1]))
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as playwright:
    context = playwright.chromium.launch().new_context()

    # A new tab for each step: loading a page again closes what it left behind
    page = view()
    expect(True, "VAOC is open")
    page.click("button")
    expect(False, "left for another page of the configurator")

    page = view()
    page.goto(URL + "other.html")
    expect(False, "left for another site")
    page.go_back()
    connected(page)
    expect(True, "came back")
    page.reload()
    connected(page)
    page.click("button")
    expect(False, "reloaded, then left")

    page = view()
    page.close(run_before_unload=True)
    expect(False, "closed the tab")

    page = context.new_page()
    page.goto(URL)
    page.click("button")
    expect(False, "left while it was connecting")

    page = view(URL + "?strict")
    page.click("button")
    expect(False, "left, in React's strict mode")
sys.exit(3 if failed else 0)  # 1 is a crash of this script
