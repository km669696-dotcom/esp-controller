# access.py - the MAC allow-list.
#
# The list is kept in RAM as a set (fast lookup on every request) and saved
# to allowlist.json on flash whenever it changes, so a reboot keeps it.

import json


def normalize_mac(mac):
    """'AA-BB-CC-DD-EE-FF' / 'aabb.ccdd.eeff' -> 'aa:bb:cc:dd:ee:ff', or None."""
    if not isinstance(mac, str):
        return None
    hexdigits = "".join(c for c in mac.lower() if c in "0123456789abcdef")
    stripped = "".join(c for c in mac.lower() if c not in ":-. ")
    if len(hexdigits) != 12 or len(stripped) != 12:
        return None
    return ":".join(hexdigits[i:i + 2] for i in range(0, 12, 2))


class AllowList:
    def __init__(self, path, defaults):
        self.path = path
        self.macs = set()
        # The team phones from config.py are always allowed, so a lost or
        # broken file can never lock the team out of its own board.
        for m in defaults:
            n = normalize_mac(m)
            if n:
                self.macs.add(n)
        # Devices added at runtime (e.g. the TA's phone) come from flash.
        try:
            with open(path) as f:
                for m in json.load(f):
                    n = normalize_mac(m)
                    if n:
                        self.macs.add(n)
        except (OSError, ValueError, TypeError):
            pass                     # first boot: no file yet
        self.save()

    def save(self):
        try:
            with open(self.path, "w") as f:
                json.dump(sorted(self.macs), f)
        except OSError as e:
            print("allow-list not saved:", e)

    def contains(self, mac):
        return mac is not None and mac in self.macs

    def add(self, mac):
        n = normalize_mac(mac)
        if n is None:
            return False
        self.macs.add(n)
        self.save()
        return True

    def remove(self, mac):
        n = normalize_mac(mac)
        if n is None or n not in self.macs:
            return False
        self.macs.discard(n)
        self.save()
        return True

    def as_list(self):
        return sorted(self.macs)
