# wifi_ap.py - Network and link layer.
#
# The ESP32 runs its own WPA2 access point. Its built-in DHCP server gives
# each phone an address in 192.168.4.0/24 and the ESP32 itself is 192.168.4.1.
#
# For access control we need the MAC address that belongs to the IP address
# of each TCP connection. Since MicroPython 1.29 the ESP32 port returns
# station entries that contain both the MAC (6 raw bytes) and the IP the
# DHCP server leased to it. Older versions return only the MAC, so there is
# no way to match a connection to a MAC: the server then refuses everyone.

import time
import network


def start_ap(cfg):
    """Start the WPA2 access point and return the WLAN object."""
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    try:
        ap.config(ssid=cfg.SSID, key=cfg.PASSWORD,
                  authmode=network.AUTH_WPA2_PSK, max_clients=cfg.MAX_CLIENTS)
    except (TypeError, ValueError, OSError):
        # Older keyword names ("essid", "password") on some firmware builds.
        ap.config(essid=cfg.SSID, password=cfg.PASSWORD,
                  authmode=network.AUTH_WPA2_PSK, max_clients=cfg.MAX_CLIENTS)
    for _ in range(50):              # wait up to 5 s for the radio
        if ap.active():
            break
        time.sleep_ms(100)
    return ap


def ap_ip(ap):
    try:
        return ap.ipconfig("addr4")[0]
    except Exception:
        return ap.ifconfig()[0]


def format_mac(raw):
    """b'\\xaa\\xbb...' -> 'aa:bb:...'"""
    return ":".join("%02x" % b for b in raw)


def _parse_station(entry):
    """Return (mac_str or None, ip_str or None) for one 'stations' entry.

    The exact tuple layout differs between ports and versions, so we look at
    the type of each field instead of trusting its position:
      6 bytes  -> MAC address
      'a.b.c.d' string, 4 bytes or a 4-tuple of ints -> IPv4 address
    """
    items = entry if isinstance(entry, (tuple, list)) else (entry,)
    mac = None
    ip = None
    for it in items:
        if isinstance(it, (bytes, bytearray)):
            if len(it) == 6:
                mac = format_mac(it)
            elif len(it) == 4:
                ip = ".".join(str(b) for b in it)
        elif isinstance(it, str) and it.count(".") == 3:
            ip = it
        elif isinstance(it, (tuple, list)) and len(it) == 4 \
                and all(isinstance(x, int) for x in it):
            ip = ".".join(str(x) for x in it)
    if ip == "0.0.0.0":
        ip = None
    return mac, ip


def stations(ap):
    """List of (mac, ip) for every device associated with the AP right now."""
    try:
        raw = ap.status("stations")
    except Exception:
        return []
    return [_parse_station(e) for e in raw]


def mac_for_ip(ap, ip):
    """MAC of the associated device holding this IP, or None if unknown."""
    for mac, sip in stations(ap):
        if sip == ip and mac:
            return mac
    return None
