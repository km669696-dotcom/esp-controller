# Fake network module. Stations are given as "ip=mac,ip=mac" in SIM_STATIONS.
# Format mimics MicroPython 1.29: (mac_bytes, ip_string).
import os

AP_IF = 1
STA_IF = 0
AUTH_WPA2_PSK = 3


class WLAN:
    def __init__(self, iface):
        self._active = False
        self._cfg = {}

    def active(self, v=None):
        if v is None:
            return self._active
        self._active = bool(v)

    def config(self, **kw):
        self._cfg.update(kw)
        print("[sim] AP config:", kw)

    def ipconfig(self, key):
        return ("192.168.4.1", "255.255.255.0")

    def status(self, what=None):
        out = []
        for pair in os.environ.get("SIM_STATIONS", "").split(","):
            if "=" in pair:
                ip, mac = pair.split("=")
                out.append((bytes(int(x, 16) for x in mac.split(":")), ip))
        return out
