# app.py - Application layer: access control, routing, JSON API, logging.
#
# Order of checks for every request:
#   1. Find the client's MAC from its IP (ARP-like lookup in the AP's
#      station table). Unknown MAC -> refuse (403).
#   2. MAC not on the allow-list -> 403 (HTML page for browsers that shows
#      the device's own MAC, JSON for /api/ paths).
#   3. Request bytes were not valid HTTP -> 400.
#   4. Route: known method + path -> handler, anything else -> 404.
# Then one log line is printed on the serial console.

import json

import httpproto
import wifi_ap
from access import normalize_mac

try:
    from time import ticks_ms, ticks_diff
except ImportError:
    from server import ticks_ms, ticks_diff

FORBIDDEN_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>403 Forbidden</title>
<style>
body{font-family:system-ui,sans-serif;background:#1b1d22;color:#eee;margin:0;
display:flex;min-height:100vh;align-items:center;justify-content:center}
.card{background:#262932;border-radius:16px;padding:28px;max-width:360px;margin:16px}
h1{color:#ff6b6b;margin:0 0 8px}code{display:block;font-size:1.35em;background:#111;
padding:12px;border-radius:8px;margin:12px 0;letter-spacing:1px;text-align:center}
p{color:#bbb;line-height:1.45}
</style></head><body><div class="card">
<h1>403 Forbidden</h1>
<p>This device is not on the team's allow-list.</p>
<p>Your MAC address:</p><code>%s</code>
<p>Your IP address: %s</p>
<p>Ask the team to register this MAC address. If it changes every time,
turn off "Private Wi-Fi Address" (iPhone) or choose "Use device MAC" (Android)
for this network.</p>
</div></body></html>"""


class App:
    def __init__(self, cfg, ap, led, touch, allow, index_html):
        self.cfg = cfg
        self.ap = ap
        self.led = led
        self.touch = touch
        self.allow = allow
        self.index_html = index_html
        self.last_touch_poll = ticks_ms()

    # ---- state -------------------------------------------------------------
    def led_state(self):
        return "on" if self.led.value() else "off"

    def status(self):
        return {"led": self.led_state(), "touches": self.touch.count}

    def tick(self):
        """Called by the server loop between network events."""
        now = ticks_ms()
        if ticks_diff(now, self.last_touch_poll) >= self.cfg.TOUCH_PERIOD_MS:
            self.last_touch_poll = now
            if self.touch.poll():
                print("TOUCH count=%d" % self.touch.count)

    # ---- request entry point (called by server.py) -------------------------
    def handle(self, req, ip):
        mac = wifi_ap.mac_for_ip(self.ap, ip)
        allowed = self.allow.contains(mac)   # False when mac is None
        path = req.path if req else "-"
        method = req.method if req else "-"

        if not allowed:
            status, ctype, body = self._forbidden(path, ip, mac)
        elif req is None:
            status, ctype, body = 400, "application/json", \
                json.dumps({"error": "malformed HTTP request"})
        else:
            status, ctype, body = self._route(req, ip, mac)

        # one line per request: ALLOW/DENY, IP, MAC, method + path, status
        print("%s %s %s %s %s %d" % ("ALLOW" if allowed else "DENY", ip,
                                     mac or "unknown", method, path, status))
        return httpproto.response(status, body, ctype)

    def _forbidden(self, path, ip, mac):
        if path.startswith("/api/"):
            return 403, "application/json", json.dumps(
                {"error": "forbidden", "mac": mac, "ip": ip})
        return 403, "text/html; charset=utf-8", \
            FORBIDDEN_PAGE % (mac or "unknown (refused)", ip)

    # ---- routing -----------------------------------------------------------
    def _route(self, req, ip, mac):
        m, p = req.method, req.path
        if m == "GET" and p in ("/", "/index.html"):
            return 200, "text/html; charset=utf-8", self.index_html
        if m == "GET" and p == "/api/status":
            return self._json(200, self.status())
        if m == "POST" and p == "/api/led":
            return self._set_led(req)
        if m == "GET" and p == "/api/clients":
            return self._json(200, self._clients())
        # extra endpoints (allowed by the spec: "You may add more endpoints")
        if m == "GET" and p == "/api/whoami":
            return self._json(200, {"mac": mac, "ip": ip})
        if m == "GET" and p == "/api/allowlist":
            return self._json(200, {"allowed": self.allow.as_list()})
        if m == "POST" and p in ("/api/allow", "/api/revoke"):
            return self._edit_allowlist(req, p == "/api/allow", mac)
        return self._json(404, {"error": "not found", "method": m, "path": p})

    @staticmethod
    def _json(status, obj):
        return status, "application/json", json.dumps(obj)

    @staticmethod
    def _body_json(req):
        """Decoded JSON object from the body, or None if it is not one."""
        try:
            data = json.loads(req.body.decode("utf-8"))
        except Exception:            # not UTF-8 or not JSON
            return None
        return data if isinstance(data, dict) else None

    def _set_led(self, req):
        data = self._body_json(req)
        if data is None:
            return self._json(400, {"error": "body must be JSON like {\"state\": \"on\"}"})
        state = data.get("state")
        if state not in ("on", "off"):
            return self._json(400, {"error": "state must be \"on\" or \"off\""})
        self.led.value(1 if state == "on" else 0)
        return self._json(200, {"led": state})

    def _clients(self):
        out = []
        for smac, sip in wifi_ap.stations(self.ap):
            out.append({"mac": smac, "ip": sip,
                        "allowed": self.allow.contains(smac)})
        return out

    def _edit_allowlist(self, req, add, own_mac):
        data = self._body_json(req)
        mac = normalize_mac(data.get("mac")) if data else None
        if mac is None:
            return self._json(400, {"error": "body must be {\"mac\": \"aa:bb:cc:dd:ee:ff\"}"})
        if not add and mac == own_mac:
            return self._json(400, {"error": "you cannot remove your own device"})
        if add:
            self.allow.add(mac)
        else:
            self.allow.remove(mac)
        print("ALLOWLIST %s %s by %s" % ("add" if add else "remove", mac, own_mac))
        return self._json(200, {"allowed": self.allow.as_list()})
