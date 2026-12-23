# touch.py - counts finger touches on the jumper wire (GPIO 4).
#
# A finger changes the pin's capacitance, so TouchPad.read() changes a lot.
# 1. At start-up, with nobody touching, we average 20 readings = baseline.
# 2. Every 100 ms (called from the server loop) we read the pad once.
# 3. Reading more than 30 % away from baseline  -> finger down -> count + 1.
#    Reading back within 15 % of baseline       -> finger up.
#    The gap between 30 % and 15 % (hysteresis) stops a single touch that
#    wobbles around the threshold from being counted twice.
# 4. While nobody touches, the baseline slowly follows the reading so that
#    temperature or humidity drift does not create fake touches.
# We use the distance |reading - baseline| so it works both on the classic
# ESP32 (reading drops) and on S2/S3 chips (reading rises).

import time
from machine import Pin, TouchPad


class TouchCounter:
    def __init__(self, pin, threshold=0.30, release=0.15):
        self.pad = TouchPad(Pin(pin))
        self.threshold = threshold
        self.release = release
        self.count = 0
        self.pressed = False
        self.baseline = self.calibrate()

    def _read(self):
        try:
            return self.pad.read()
        except ValueError:           # rare read glitch: just skip this sample
            return None

    def calibrate(self, samples=20):
        total = 0
        n = 0
        for _ in range(samples):
            v = self._read()
            if v is not None:
                total += v
                n += 1
            time.sleep_ms(20)
        base = total / n if n else 1
        return base if base > 0 else 1

    def poll(self):
        """Read once. Return True exactly once per new touch."""
        v = self._read()
        if v is None:
            return False
        change = abs(v - self.baseline) / self.baseline
        if not self.pressed:
            if change > self.threshold:
                self.pressed = True
                self.count += 1
                return True
            if change < self.release:
                # untouched: track slow drift (2 % weight per sample)
                self.baseline = self.baseline * 0.98 + v * 0.02
        elif change < self.release:
            self.pressed = False
        return False
