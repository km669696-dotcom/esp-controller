# config.py - every setting the team may need to change lives here.
#
# Before the demo:
#   1. Put your team number in TEAM_NUMBER (two digits, e.g. "07").
#   2. Choose a Wi-Fi password (WPA2 needs at least 8 characters).
#   3. Put the real MAC addresses of the team phones in DEFAULT_ALLOWED
#      (open the dashboard once from each phone: the 403 page shows its MAC).

TEAM_NUMBER = "22"                   # team 22
SSID = "CN-Team" + TEAM_NUMBER       # required name: CN-TeamNN
PASSWORD = "cnteam2026"              # <-- change me (8-63 characters)
MAX_CLIENTS = 6                      # Wi-Fi stations the AP accepts at once

# Hardware
LED_PIN = 2                          # built-in LED
TOUCH_PIN = 4                        # jumper wire = touch pad (never GPIO 0 or 2)
TOUCH_PERIOD_MS = 100                # read the pad 10 times per second
TOUCH_THRESHOLD = 0.30               # count a touch when reading moves > 30 % from baseline
TOUCH_RELEASE = 0.15                 # finger counts as lifted when back within 15 %

# TCP / HTTP
HTTP_PORT = 80
MAX_CONNECTIONS = 8                  # open TCP connections served at the same time
CONN_TIMEOUT_MS = 5000               # drop a connection that is silent this long
MAX_REQUEST_BYTES = 4096             # bigger requests get 400

# Access control
ALLOWLIST_FILE = "allowlist.json"    # saved on the board's flash, survives reboots
# Used only the first time, when allowlist.json does not exist yet.
# Format: lower-case, colon separated.
DEFAULT_ALLOWED = [
    "9c:60:76:cf:3a:d8",    # team phone 1 (iPhone)
    # "aa:bb:cc:dd:ee:01",  # Mariam Hegazy  (22002199) - phone
    # "aa:bb:cc:dd:ee:02",  # Khaled Mohamed (22002427) - phone
    # "aa:bb:cc:dd:ee:03",  # Seif Rabei     (22002240) - phone
]
