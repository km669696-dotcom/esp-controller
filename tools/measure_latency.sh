#!/usr/bin/env bash
# Performance metric 1 from the laptop: round-trip time of GET /api/status.
# Usage: ./tools/measure_latency.sh [count] [host]
N=${1:-10}; H=${2:-192.168.4.1}
for i in $(seq 1 "$N"); do
  curl -o /dev/null -s -w "%{time_total}\n" "http://$H/api/status"
done | awk '{ ms=$1*1000; printf "run %2d: %7.1f ms\n", NR, ms; s+=ms;
              if (NR==1||ms<mn) mn=ms; if (ms>mx) mx=ms }
            END { printf "average %.1f ms  (min %.1f, max %.1f, n=%d)\n", s/NR, mn, mx, NR }'
