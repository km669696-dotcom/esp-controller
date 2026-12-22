# Run the real firmware on a laptop with fake hardware, for testing the
# TCP server and HTTP API with curl / nc. Usage:
#   SIM_STATIONS="127.0.0.1=aa:bb:cc:00:00:01" python3 sim/run_sim.py
import os, sys, time

here = os.path.dirname(os.path.abspath(__file__))
fw = os.path.join(here, "..", "firmware")
sys.path[:0] = [os.path.join(here, "fakes"), fw]
os.chdir(fw)
time.sleep_ms = lambda ms: time.sleep(ms / 1000)

import config
config.HTTP_PORT = int(os.environ.get("SIM_PORT", "8080"))
config.ALLOWLIST_FILE = os.environ.get("SIM_ALLOWLIST", "/tmp/esp_allowlist.json")
config.DEFAULT_ALLOWED = os.environ.get("SIM_ALLOWED", "").split(",")

import main
main.main()
