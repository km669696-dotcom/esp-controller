#!/usr/bin/env bash
# Upload the firmware to the ESP32 with mpremote (pip install mpremote).
# Usage: ./tools/deploy.sh            (auto-detects the board)
#        ./tools/deploy.sh /dev/ttyUSB0
set -e
cd "$(dirname "$0")/../firmware"
PORT=${1:+connect $1}
mpremote $PORT exec "import os; print(os.uname())"
mpremote $PORT mkdir :www 2>/dev/null || true
for f in boot.py config.py wifi_ap.py touch.py access.py httpproto.py server.py app.py main.py; do
  mpremote $PORT cp "$f" ":$f"
done
mpremote $PORT cp www/index.html :www/index.html
echo "Uploaded. Resetting board..."
mpremote $PORT reset
