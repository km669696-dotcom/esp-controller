# Work split and commit plan

The grade checks that every member commits a similar amount and can explain
the design in the oral defense. Each member owns one layer, commits it from
their **own GitHub account**, and studies the other two layers before the demo.

| Week | Mariam Hegazy (22002199) | Khaled Mohamed (22002427) | Seif Rabei (22002240) |
|---|---|---|---|
| 1 Network up | flash MicroPython 1.29+, `wifi_ap.py`, `config.py`, `boot.py` | create the GitHub repo, first `server.py` (hello page), `httpproto.py` | `main.py` skeleton, first `www/index.html` |
| 2 LED and touch | IP to MAC lookup (`stations`, `mac_for_ip`) | non-blocking poll loop, timeouts, error handling | `touch.py`, `/api/status`, `/api/led`, dashboard buttons and counter |
| 3 Access control | `access.py`, 403 page, allow/revoke endpoints | 400/404 handling, `sim/`, `tools/test_api.sh` | `/api/clients`, device list with Allow/Remove, live polling |
| 4 Report and demo | README §4.1, §4.2, §5 | README §4.3, §4.4, §7; latency metric | README §4.5, §4.6, §6.2; touch-delay video |

## Questions each member should be able to answer
* Why does the server refuse a client whose MAC it can't find? How is the MAC found from an IP?
* What happens, step by step, when `nc` sends `GET /` and then Ctrl+C?
* Why `select.poll()` instead of threads or a blocking loop?
* Why does one long touch count exactly once? (hysteresis: 30 % / 15 %)
* What is the expected touch delay, and where does each part of it come from?
* Name three limitations of MAC filtering and a better alternative.
* Why 403 before 404? Why `Cache-Control: no-store`?
