# main.py - starts everything. MicroPython runs this after boot.py.
#
#   Wi-Fi AP (WPA2, DHCP)  ->  TCP server on port 80  ->  HTTP/JSON app
#   LED on GPIO 2, touch pad on GPIO 4 (read every 100 ms from the loop)

import gc
import os
import time

from machine import Pin

import config
import wifi_ap
from access import AllowList
from app import App
from server import Server
from touch import TouchCounter


def load_file(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    print("MicroPython:", os.uname().release, "(need 1.29.0 or newer)")

    led = Pin(config.LED_PIN, Pin.OUT, value=0)
    ap = wifi_ap.start_ap(config)
    print("AP '%s' up at %s" % (config.SSID, wifi_ap.ap_ip(ap)))

    touch = TouchCounter(config.TOUCH_PIN, config.TOUCH_THRESHOLD,
                         config.TOUCH_RELEASE)
    print("touch baseline: %d" % touch.baseline)

    allow = AllowList(config.ALLOWLIST_FILE, config.DEFAULT_ALLOWED)
    print("allow-list:", allow.as_list())

    app = App(config, ap, led, touch, allow, load_file("www/index.html"))
    srv = Server(config.HTTP_PORT, app.handle, config.MAX_CONNECTIONS,
                 config.CONN_TIMEOUT_MS, config.MAX_REQUEST_BYTES)
    srv.start()
    gc.collect()
    print("HTTP server on port %d - open http://%s/" % (config.HTTP_PORT,
                                                       wifi_ap.ap_ip(ap)))
    srv.run_forever(app.tick)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:        # Ctrl+C in Thonny: stop, keep REPL
        print("stopped")
    except Exception as e:           # anything else: restart the board
        import sys
        sys.print_exception(e) if hasattr(sys, "print_exception") else print(e)
        print("restarting in 5 s ...")
        time.sleep(5)
        import machine
        machine.reset()
