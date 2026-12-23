# boot.py - runs first on every reset, then MicroPython runs main.py.
# Kept minimal on purpose: all the real work starts in main.py.
import gc

gc.collect()
