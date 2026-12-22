# cgm.py — what the glucose sources share: their errors, and a 5-minute grid for the graph.
#
# Every source (dexcom.py, nightscout.py, libre.py) has readings(now=None) returning
# [(epoch_ms, mg_dl), ...] oldest first, and raises an error with auth = True when the login or
# token is rejected; the mug then stops asking until new settings arrive.
#
# Also the time according to the servers: every answer carries it (the Date header), and the mug's
# own clock can be off after a restart or a sleep. A clock that is a little fast asks before the
# reading is there, and one that is 11 minutes fast turns every value grey.

import time

MONTHS = "JanFebMarAprMayJunJulAugSepOctNovDec"
server = None          # (epoch ms, ticks_ms) from the latest answer; None after a sleep
STEP = 300000          # the graph draws one reading per 5 minutes
SPAN = 6 * 3600000     # and 6 hours of them


class CgmError(Exception):
    auth = False


class AuthError(CgmError):
    auth = True


def http_date(text):
    """'Tue, 22 Dec 2026 10:39:05 GMT' -> epoch ms, or None."""
    import clock
    try:
        _, d, mon, y, hms, _ = text.split()
        h, m, s = hms.split(":")
        month = MONTHS.index(mon) // 3 + 1
        return (clock.days_from_civil(int(y), month, int(d)) * 86400
                + int(h) * 3600 + int(m) * 60 + int(s)) * 1000
    except (ValueError, AttributeError):
        return None


def heard(response):
    """Note the server's time from an answer, when the firmware's requests keeps the headers."""
    global server
    headers = getattr(response, "headers", None)
    if not isinstance(headers, dict):
        return
    for name in headers:
        if str(name).lower() == "date":
            t = http_date(headers[name])
            if t is not None and t > 1700000000000:
                server = (t, time.ticks_ms())
            return


def hexdigest(name, text):
    """'sha256' or 'sha1' of text as lowercase hex (LibreLinkUp's account-id, Nightscout's secret)."""
    import binascii
    import hashlib
    if not hasattr(hashlib, name):          # a firmware without it: retrying will not help
        raise AuthError(name + " is missing on this mug")
    return binascii.hexlify(getattr(hashlib, name)(text.encode()).digest()).decode()


def grid(points):
    """Sorted readings at about one per 5 minutes over the last 6 hours: denser data (1-minute
    sensors) is thinned, sparser data (LibreLinkUp's 15-minute history) is filled in by straight
    lines between neighbours less than 20 minutes apart. The newest reading is always kept."""
    points = sorted(points)
    if not points:
        return []
    start = points[-1][0] - SPAN
    kept = []
    for t, v in reversed(points):                  # thin from the newest backwards
        if t < start:
            break
        if not kept or kept[-1][0] - t >= STEP - 30000:
            kept.append((t, v))
    kept.reverse()
    out = []
    for i in range(len(kept)):
        t, v = kept[i]
        out.append((t, v))
        if i + 1 < len(kept):
            t1, v1 = kept[i + 1]
            gap = t1 - t
            if STEP * 3 // 2 <= gap <= 4 * STEP:
                k = 1
                while t + k * STEP < t1 - STEP // 2:
                    f = k * STEP / gap
                    out.append((t + k * STEP, v + (v1 - v) * f))
                    k += 1
    return out
