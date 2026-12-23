# ESP Controller: CN-Team22

CSEN B403 Introduction to Communication Networks, Winter 2026, course project.

An ESP32 runs its own WPA2 Wi-Fi network and a web server we wrote on top of
MicroPython sockets. Registered phones open a dashboard at
`http://192.168.4.1/` that switches the on-board LED on and off and shows,
live, how many times the touch wire has been touched. Devices whose MAC
address is not on the allow-list get `403 Forbidden`.

| Member | ID | Main responsibility |
|---|---|---|
| Mariam Hegazy | 22002199 | Network and link layer, access control (`wifi_ap.py`, `access.py`, 403 page) |
| Khaled Mohamed | 22002427 | Transport layer and HTTP parsing (`server.py`, `httpproto.py`), simulator and tests, latency metric |
| Seif Rabei | 22002240 | Application layer (`app.py`, `touch.py`, `www/index.html`), touch-delay metric |

---

## 1. Repository layout

```
esp-controller/
├── firmware/              everything that is copied to the ESP32
│   ├── boot.py            runs first on reset (minimal)
│   ├── main.py            entry point: wires all parts together
│   ├── config.py          SSID, password, pins, timeouts, allowed MACs
│   ├── wifi_ap.py         Network/link layer: WPA2 AP, station table, IP to MAC
│   ├── server.py          Transport layer: non-blocking TCP server (select.poll)
│   ├── httpproto.py       HTTP/1.1 request parser and response builder
│   ├── app.py             Application layer: access control, routes, JSON, logging
│   ├── access.py          MAC allow-list (RAM set + allowlist.json on flash)
│   ├── touch.py           capacitive touch counter with hysteresis
│   └── www/index.html     dashboard (HTML + CSS + JS in one file)
├── tools/
│   ├── deploy.sh          upload firmware with mpremote
│   ├── test_api.sh        the TA's demo commands with expected status codes
│   └── measure_latency.sh curl round-trip measurement (10 runs, average)
├── sim/                   run the same firmware on a laptop with fake hardware
│   ├── run_sim.py
│   └── fakes/machine.py, fakes/network.py
└── docs/work-split.md     who does what, commit plan
```

---

## 2. Setup

### 2.1 What you need
One ESP32 dev board (LED on GPIO 2), a USB **data** cable, one jumper wire in
GPIO 4 (a bit of aluminium foil on the free end helps), two or more phones, and a laptop.

### 2.2 Flash MicroPython 1.29.0 or newer
Version 1.29 is required: older versions do not report which IP address belongs
to which MAC, so the server could not do access control and would refuse everyone.

1. Install [Thonny](https://thonny.org).
2. *Tools → Options → Interpreter →* "MicroPython (ESP32)" → *Install or update MicroPython*.
   Choose the ESP32 variant and version 1.29.x or newer.
3. In the Thonny shell, check: `import os; os.uname()`

### 2.3 Configure
Edit `firmware/config.py`:
```python
TEAM_NUMBER = "22"          # team number -> SSID "CN-Team22"
PASSWORD = "something-8+"   # WPA2 passphrase, 8-63 characters
DEFAULT_ALLOWED = ["aa:bb:cc:dd:ee:01", ...]   # the team phones
```

### 2.4 Upload
* **Thonny:** open the `firmware` folder in the Files pane, select all files
  and the `www` folder → right-click → *Upload to /*. Press the board's EN/RESET button.
* **mpremote:** `pip install mpremote`, then `./tools/deploy.sh`

The serial console shows:
```
AP 'CN-Team22' up at 192.168.4.1
touch baseline: 512
HTTP server on port 80 - open http://192.168.4.1/
```

### 2.5 Phones
1. **Turn off MAC randomisation for this network**, or your MAC changes and you lock yourself out:
   iPhone: *Wi-Fi → (i) → Private Wi-Fi Address → Off* (or *Fixed*);
   Android: *Wi-Fi → network → Privacy → Use device MAC*.
2. Join `CN-Team22` and open `http://192.168.4.1/`.
   The phone is not registered yet, so it sees the **403 page showing its own MAC**.
3. Put that MAC in `DEFAULT_ALLOWED` and upload `config.py` again, **or**, from a phone
   that is already allowed, tap **Allow** next to the device in *Connected devices*.
   The allow-list is saved to `allowlist.json` on the board, so it survives reboots.

### 2.6 During the demo
* The TA's phone and laptop join the network and get 403.
* On a team phone, tap **Allow** next to their MAC. They are let in on the next request.
* The TA runs the commands in `tools/test_api.sh`.

---

## 3. API

| Request | Reply |
|---|---|
| `GET /` | 200, dashboard HTML |
| `GET /api/status` | 200, `{"led": "on"\|"off", "touches": N}` |
| `POST /api/led` body `{"state":"on"}` / `{"state":"off"}` | 200, `{"led": "on"}` |
| `GET /api/clients` | 200, `[{"mac": ..., "ip": ..., "allowed": true\|false}, ...]` |
| *extra:* `GET /api/whoami` | 200, `{"mac": ..., "ip": ...}` of the caller |
| *extra:* `GET /api/allowlist` | 200, `{"allowed": [...]}` |
| *extra:* `POST /api/allow` / `POST /api/revoke` body `{"mac": "..."}` | 200, `{"allowed": [...]}` |

| Status | When |
|---|---|
| 200 OK | the request worked |
| 400 Bad Request | body not JSON, unknown `state`, invalid MAC, or bytes that are not valid HTTP |
| 403 Forbidden | MAC not on the allow-list **or MAC unknown** (HTML page for browsers, JSON for `/api/...`) |
| 404 Not Found | any other path, or a known path with the wrong method |

Order of checks: **access control first** (403), then HTTP validity (400), then routing (404/200).
So an unregistered device learns nothing about the API, not even which paths exist.

Serial log, one line per request:
```
ALLOW 192.168.4.2 3c:22:fb:9a:10:7e GET /api/status 200
DENY 192.168.4.4 a6:01:77:c2:5e:19 GET / 403
DENY 192.168.4.5 unknown GET /api/status 403
```

---

## 4. Design decisions, layer by layer

### 4.1 Link layer: Wi-Fi and WPA2 (`wifi_ap.py`)
* The ESP32 is put in **access point mode** (`network.WLAN(network.AP_IF)`), so it needs no
  university Wi-Fi and no internet connection. The phones talk to it directly.
* **WPA2-PSK** (`authmode=AUTH_WPA2_PSK`): every frame is encrypted with AES-CCMP using
  keys derived from the passphrase in a 4-way handshake. People nearby who don't know the
  password cannot join or read the traffic. Plain WPA (TKIP) and open mode are not used.
* `max_clients = 6`: the requirement is 2 phones + 1 laptop, plus the TA's phone and laptop,
  with one spare. Every extra station uses ESP32 RAM.
* **MAC addresses** are link-layer identifiers. The AP learns each station's MAC when it
  associates and keeps it in its station table. That table is our only reliable source of MACs.
  We never trust a MAC sent by the client in HTTP.

### 4.2 Network layer: IP and DHCP
* The AP interface has the fixed address **192.168.4.1/24** (MicroPython's default), which is
  also the gateway the phones are given.
* The ESP32's built-in **DHCP server** gives each phone an address from the same /24
  (192.168.4.2, .3, ...). Phones need no manual setup.
* **IP to MAC matching:** a TCP connection only tells us the client's *IP*
  (`accept()` returns `(ip, port)`). From MicroPython 1.29, `ap.status('stations')` returns
  each station's MAC **together with the IP its DHCP lease gave it**. `wifi_ap.mac_for_ip()`
  looks up the connection's IP in that table on every request. This does the same job as an
  ARP table. The parser checks each field's *type* (6 bytes = MAC, dotted string = IP)
  rather than its position, so it does not depend on the exact tuple layout.
* If the IP is not in the table (static IP, stale lease, old firmware), the MAC is
  *unknown* and the request is **refused**, as the spec requires.

### 4.3 Transport layer: TCP and our server loop (`server.py`)
* A TCP socket bound to `0.0.0.0:80`, `listen(8)`, `SO_REUSEADDR` so a quick restart doesn't fail.
* **One thread, non-blocking sockets, `select.poll()`.** We considered three designs:

  | Design | Problem |
  |---|---|
  | blocking `accept()` → `recv()` → `send()` one client at a time | one slow or silent client (e.g. `nc` with half a request) blocks everyone |
  | one thread per client (`_thread`) | threads on the ESP32 cost RAM, add race conditions on the LED and counter, and are hard to debug |
  | **event loop with poll() (chosen)** | a little more code, but no client can block another and there are no races |

* Each client is a `Conn` object with its own receive buffer, send buffer and last-activity time.
  * listening socket readable → `accept()` all waiting clients, make each non-blocking, register it with `poll`;
  * client readable → `recv()` and append; when the request is complete, build the reply;
  * client writable → `send()` the next piece of up to 1460 bytes (one TCP segment);
    when the reply has been sent, close (`Connection: close`).
* **Robustness**
  * `recv()` returning `b""` means the client closed early (e.g. `nc` + Ctrl+C). We close that connection only.
  * `POLLHUP`/`POLLERR` (connection reset) → close that connection.
  * Every connection's processing is wrapped in `try/except`, so an exception closes one connection, never the loop.
  * A silent connection is closed after **5 s** (`CONN_TIMEOUT_MS`), so the server's connection slots can't be used up.
  * At most **8** connections at once. Extra ones are closed immediately instead of queueing.
  * Requests larger than **4 KB** get 400, so a client can't fill the RAM.
* `poll()` waits at most **20 ms**. After each round the loop calls `app.tick()`, which reads the
  touch pad every 100 ms. This gives us a timer without threads or interrupts.

### 4.4 Application layer: HTTP and our JSON API (`httpproto.py`, `app.py`)
* **HTTP/1.1, one request per connection** (`Connection: close`). Keep-alive would save a
  TCP handshake, but every open connection holds RAM on the ESP32 and complicates the loop.
  On a local network the handshake costs only a few ms.
* The parser waits for the blank line (`\r\n\r\n`, also a bare `\n\n` for requests typed into
  `nc`), reads `Content-Length` and waits until the whole body has arrived. A broken request
  line, non-UTF-8 header or bad `Content-Length` → 400.
* Responses always have `Content-Type`, `Content-Length` and `Cache-Control: no-store`, so phones
  never show an old cached state.
* JSON only on the API. The body must be a JSON **object** whose `state` is exactly `"on"` or
  `"off"`, otherwise 400. A wrong method on a known path → 404, as the spec says ("any other
  path or method").
* The dashboard is **one file** (HTML + CSS + JS, about 8 KB), read into RAM once at boot and
  sent from RAM.

### 4.5 Real-time updates
* The dashboard **polls** `GET /api/status` every **500 ms** and `GET /api/clients` every 3 s.
  The next poll starts only after the previous reply has arrived (`setTimeout`, not
  `setInterval`), so a slow network never piles requests up.
* Why polling and not WebSockets or Server-Sent Events: both keep one TCP connection open per
  phone forever, which uses RAM and connection slots on the ESP32 and needs a much more complex
  server (WebSocket framing and handshake). With polling, a change on one phone shows on
  every other phone within 0.5 s plus one round trip, well inside the 2 s requirement.
* Cost: 2 phones × 2 requests/s, each about 200 bytes. That is negligible for the radio and CPU.

### 4.6 Touch counting (`touch.py`)
* At boot we average 20 readings with nobody touching: that is the **baseline**.
* The pad is read every **100 ms** (10 Hz). A touch is counted when the reading moves **more than
  30 %** from the baseline, and the finger counts as lifted only when the reading is back
  **within 15 %**. This gap (hysteresis) makes sure a reading that wobbles around 30 % during
  one long touch is counted **exactly once**.
* While nothing touches the pad, the baseline slowly follows the reading (2 % per sample),
  so temperature and humidity drift don't cause false touches.
* Any touch longer than about 100 ms is seen, and a finger tap is longer than that.

---

## 5. MAC-based access control

**How it works**
1. When a phone associates, the AP stores its MAC. When DHCP gives it an IP, the station
   table links MAC and IP.
2. For every request, `app.handle()` looks up the TCP peer's IP in that table and gets the MAC
   the *link layer* saw. The client cannot choose it through HTTP.
3. MAC on the allow-list → served. Not on it → 403 (HTML page that shows the visitor its own
   MAC so it can be registered, or JSON for API calls). **MAC unknown → 403.**
4. The allow-list is a set in RAM (fast check on every request), saved in `allowlist.json` on
   flash. The team phones in `config.py` are always added at boot, so a broken file can never
   lock the team out. Allowed devices can add or remove others from the dashboard, but not
   themselves.

**Limitations**
1. **MAC spoofing.** A MAC address is not a secret: it is sent unencrypted in every frame header
   and can be changed in software on most laptops and rooted phones. Anyone who knows the WPA2
   password and sees an allowed MAC can copy it and be let in. MAC filtering *identifies* a
   device but does not *authenticate* it.
2. **MAC randomisation.** Modern phones use a random "private" MAC per network and may rotate
   it. Unless the user turns this off, a registered phone can become "unknown" and be locked
   out, and a denied phone can come back with a new MAC.
3. **It identifies the device, not the person.** Anyone holding an allowed phone has full access.
   There are no user accounts, passwords or roles.
4. **Only works on the same link.** MACs are not carried across routers. Behind a router or NAT
   every client would appear with the router's MAC, so this design only works because the
   ESP32 is the access point itself.
5. **It depends on the IP to MAC mapping.** A client with a manually set static IP, or a stale
   DHCP lease, may not be found in the table (it is refused, which is safe but annoying), and a
   device that takes over a freed IP could briefly be mapped wrongly.
6. **No encryption or integrity above Wi-Fi.** HTTP is plain text. Any device that has the WPA2
   passphrase can still capture other stations' traffic: WPA2-PSK keys come from the shared
   passphrase plus the captured handshake.
7. **The allow-list endpoints trust every allowed device.** Any allowed phone can register
   new devices. A real system would need an admin role.

Better options would be HTTPS with a login or per-device tokens, or WPA2-Enterprise
(802.1X) with per-user credentials.

---

## 6. Performance evaluation

Both metrics were measured on 23 Dec 2026 with at least 9 runs each.

### 6.1 Latency: round-trip time of `GET /api/status`
**Method:** on the phone, the dashboard's **Measure GET /api/status (10x)** button times 10
sequential `fetch()` calls with `performance.now()` and shows each sample, the average, min and max.
We ran it 5 times (50 requests) from an iPhone connected to `CN-Team22`.

| Run | Samples (ms) | Average (ms) | Median (ms) | Min / Max (ms) |
|---|---|---|---|---|
| 1 | 60, 69, 148, 79, 64, 102, 54, 287, 53, 58 | 97.4 | 66.5 | 53 / 287 |
| 2 | 94, 65, 73, 369, 76, 90, 137, 95, 60, 45 | 110.4 | 83.0 | 45 / 369 |
| 3 | 58, 96, 98, 66, 64, 270, 71, 80, 147, 113 | 106.3 | 88.0 | 58 / 270 |
| 4 | 86, 170, 353, 193, 81, 119, 85, 79, 56, 75 | 129.7 | 85.5 | 56 / 353 |
| 5 | 74, 65, 80, 141, 108, 57, 89, 235, 87, 70 | 100.6 | 83.5 | 57 / 235 |
| **All 50** | | **108.9** | **80.5** | 45 / 369 |

**Discussion:** most requests take 55–90 ms, but every run has one or two spikes of 230–370 ms,
so the median (80.5 ms) is lower than the average (108.9 ms). The spikes come from the Wi-Fi link,
not from our server: a phone in power-saving mode sleeps between AP beacons, and a lost frame is
retransmitted at the link layer. The server itself answers in well under a millisecond (simulator
test, section 7), so almost all of the round trip is radio time.

### 6.2 Touch delay: from touching the wire until the phone's counter goes up
**Method:** we filmed the wire and the dashboard together at 30 fps (33 ms per frame) and touched
the wire 10 times. For each touch we stepped frame by frame from the frame where the finger lands
on the wire to the frame where the number changes. The first touch started before the recording
and is left out, so 9 touches are measured. Uncertainty: about ±2 frames (±70 ms) per touch, because
the finger rests near the wire for a few frames before pressing.

| Touch | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | **Average** | **Median** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Delay (ms) | 967 | 867 | 433 | 467 | 767 | 533 | 1033 | 533 | 467 | **674** | **533** |

Every touch was counted exactly once (counter 10 → 20) and every delay is well under the required
2 s (maximum 1033 ms).

**Comparison with the polling intervals.** Expected delay =
touch sampling (0 to 100 ms, avg 50) + dashboard poll wait (0 to 500 ms, avg 250) + one round trip
(median 80 ms, section 6.1). So the model predicts **about 380 ms on average and about 680 ms at worst**.
The measured average (674 ms) is higher than that prediction. Part of the difference is the
method: the video measures from the moment the finger first reaches the wire, and a finger that has
not yet pressed firmly is not detected until the reading crosses our 30 % threshold. The latency
spikes from section 6.1 also add to some touches. The shortest delays (433–533 ms) fit the model. A shorter dashboard polling interval
(`STATUS_MS`) would lower the delay at the cost of more requests per second.

---

## 7. Testing

**On a laptop, without the board** (Python 3): the `sim/` folder replaces `machine` and
`network` with fakes so the *same* `firmware/` code runs on port 8080.
```bash
SIM_STATIONS="127.0.0.1=aa:bb:cc:00:00:01,127.0.0.2=de:ad:be:ef:00:02" \
SIM_ALLOWED="aa:bb:cc:00:00:01" python3 sim/run_sim.py
# open http://127.0.0.1:8080/   (127.0.0.2 = unregistered device: curl --interface 127.0.0.2 ...)
touch /tmp/esp_touch; rm /tmp/esp_touch      # one simulated touch
```
Tested in the simulator: all demo `curl` commands (200/400/404), 403 for an unregistered and for
an unknown MAC, 20 abrupt disconnects mid-request, a silent client held open (others still
answered in under 1 ms, silent one dropped after 5 s), a request sent one byte at a time,
3 parallel clients × 30 requests with no errors, garbage bytes and an oversized request (400).

**On the board** (23 Dec 2026, ESP32 WROOM with MicroPython 1.29.0, flashed and uploaded with Thonny):
* The board starts the WPA2 network `CN-Team22`, serves `http://192.168.4.1/` and prints
  `AP 'CN-Team22' up at 192.168.4.1` and `HTTP server on port 80`.
* An unregistered iPhone got the 403 page showing its own MAC (`9c:60:76:cf:3a:d8`, IP 192.168.4.2);
  the serial log printed `DENY 192.168.4.2 9c:60:76:cf:3a:d8 GET / 403`.
* After adding that MAC to `DEFAULT_ALLOWED`, the board printed
  `allow-list: ['9c:60:76:cf:3a:d8']` and the phone could open the dashboard.
* Touch baseline at boot (no finger): about 940 on GPIO 4.

Full API check from an allowed laptop: connect to `CN-Team22` and run `./tools/test_api.sh`.

---

## 8. Demo checklist ↔ code

| Checklist item | Where |
|---|---|
| WPA2 network + DHCP | `wifi_ap.start_ap()` |
| 2 phones + laptop at once | `server.py` poll loop |
| Client disconnects mid-request | `server._on_readable()` (`b""`), `POLLHUP`, per-connection `try/except`, idle timeout |
| Dashboard served by the ESP32 | `www/index.html`, route `GET /` |
| Power ON / OFF + state shown | `app._set_led()`, dashboard bulb |
| Every touch +1 within 2 s | `touch.py` (hysteresis), 500 ms polling |
| Change on one phone appears on other | all phones poll the same `/api/status` |
| 400 and 404 | `app._set_led()`, `httpproto.parse()`, `app._route()` |
| 403 page / 403 API | `app._forbidden()` |
| Add TA phone during demo | **Allow** button → `POST /api/allow` → saved to flash |

---

## 9. Use of LLMs

We used an LLM assistant (Claude, by Anthropic) during this project. It helped us understand the
project specification, drafted the first version of the firmware, the dashboard, the laptop
simulator, the test scripts and this README, and guided us through flashing MicroPython and
uploading the code with Thonny. It also operated Thonny and GitHub on Khaled's laptop, with his
permission, to upload the firmware to the board, to commit Khaled's files and to edit this README.
It also stepped through our touch-delay video frame by frame to read the frame numbers in section 6.2.

What we did ourselves: we flashed and ran the code on our own ESP32, tested it with our own phones
(including the 403 page and the allow-list), Mariam and Seif committed their parts from their own
GitHub accounts, and we took all the performance measurements in section 6 ourselves. The LLM did not invent any of the measured
numbers. Each member is responsible for understanding and explaining every file in the
repository (see `docs/work-split.md` for the questions we prepared with).
