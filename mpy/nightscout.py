# nightscout.py — reads glucose from a Nightscout site, which many CGM setups upload to: xDrip+,
# Juggluco, AAPS, Loop, Spike, and bridges for Dexcom, Libre, Medtronic and Eversense.
#
# It asks for the plain-text list (/api/v1/entries/sgv.txt, one reading per line) and reads it
# line by line straight from the connection, so even a 1-minute sensor's 6 hours never sit in
# memory at once. The access is one of:
#   - nothing, for a site anyone may read
#   - an access token from the site's admin tools ("readable-0123456789abcdef"), sent as ?token=
#   - the site's API_SECRET, sent as its SHA-1 in the api-secret header

import requests

import cgm

TIMEOUT = 10


def _is_token(text):
    """Access tokens are <name>-<16 hex digits>; anything else is taken as the API_SECRET."""
    i = text.rfind("-")
    tail = text[i + 1:]
    return i > 0 and len(tail) == 16 and all(c in "0123456789abcdef" for c in tail)


def parse_line(line):
    """'"2026-12-02T09:55:00.000Z"<tab>1796100000000<tab>123<tab>"Flat"<tab>"xDrip"' ->
    (epoch_ms, mg_dl), or None. Takes the first 13-digit number as the time and the next
    plausible number as the value, so the column order does not matter much."""
    t = None
    for field in line.strip().split("\t"):
        field = field.strip('"')
        if not field or not field.replace(".", "", 1).isdigit():
            continue
        n = int(field) if field.isdigit() else float(field)   # times as int: the mug's floats are 32-bit
        if t is None:
            if n > 1000000000000:
                t = n
        elif 20 <= n <= 700:
            return t, int(n + 0.5)
    return None


def _lines(response):
    raw = getattr(response, "raw", None)
    if raw is not None and hasattr(raw, "readline"):
        while True:
            line = raw.readline()
            if not line:
                return
            yield line.decode() if isinstance(line, bytes) else line
    else:
        for line in response.text.split("\n"):
            yield line


class Nightscout:
    def __init__(self, url, token=""):
        url = url.strip()
        while url.endswith("/"):
            url = url[:-1]
        self.url = url
        self.token = token.strip()

    def readings(self, now=None):
        """[(epoch_ms, mg_dl), ...] oldest first, about one per 5 minutes over the last 6 hours."""
        url = self.url + "/api/v1/entries/sgv.txt?count="
        if now is None:
            url += "72"
        else:   # find[date][$gte] = 6 hours ago; up to 400 lines for 1-minute sensors
            url += "400&find%%5Bdate%%5D%%5B%%24gte%%5D=%d" % (now - cgm.SPAN - cgm.STEP)
        headers = {"Accept": "text/plain"}
        if self.token:
            if _is_token(self.token):
                url += "&token=" + self.token
            else:
                headers["api-secret"] = cgm.hexdigest("sha1", self.token)
        response = None
        try:
            response = requests.get(url, headers=headers, timeout=TIMEOUT)
            cgm.heard(response)
            if response.status_code in (401, 403):
                raise cgm.AuthError("Nightscout rejected the token")
            if response.status_code != 200:
                raise cgm.CgmError("HTTP %d" % response.status_code)
            points = []
            for line in _lines(response):
                p = parse_line(line)
                # thin while reading (newest first): about one reading per 5 minutes is kept
                if p is not None and (not points or abs(points[-1][0] - p[0]) >= cgm.STEP - 30000):
                    points.append(p)
        finally:
            if response is not None:
                response.close()
        return cgm.grid(points)
