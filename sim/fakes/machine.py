# Fake machine module so the firmware runs on a laptop (CPython).
# Touch: create the file /tmp/esp_touch to "put a finger on" the wire.
import os

TOUCH_FILE = os.environ.get("SIM_TOUCH_FILE", "/tmp/esp_touch")


class Pin:
    OUT = 1
    IN = 0

    def __init__(self, num, mode=None, value=None):
        self.num = num
        self._v = value or 0

    def value(self, v=None):
        if v is None:
            return self._v
        self._v = 1 if v else 0
        print("[sim] GPIO%d -> %d" % (self.num, self._v))


class TouchPad:
    def __init__(self, pin):
        self.pin = pin

    def read(self):
        return 120 if os.path.exists(TOUCH_FILE) else 400


def reset():
    raise SystemExit("[sim] machine.reset()")
