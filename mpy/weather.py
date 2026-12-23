# weather.py — the weather at a chosen place, as one more short view in the graph's cycle:
# an animated picture on the left (sun, moon and stars, clouds, fog, rain, snow, thunder) and
# the temperature on the right.
#
# The data come from Open-Meteo (open-meteo.com, free, no key or account): one small HTTPS call
# every 30 minutes with the place's latitude and longitude, rounded to about 1 km by the page.
# Nothing else is sent. Imported only when weather is switched on in the settings.

import json
import math
import time

import requests

import cgm

URL = ("https://api.open-meteo.com/v1/forecast?latitude=%.2f&longitude=%.2f"
       "&current=temperature_2m,weather_code,is_day")
TIMEOUT = 10
EVERY_MS = 30 * 60000          # ask every 30 minutes ...
RETRY_MS = 5 * 60000           # ... or 5 minutes after a failure
WAKE_MS = 30000       # after a sleep, wait this long before asking
FRESH_MS = 3 * 3600000         # older weather is not shown at all
TWILIGHT_S = 45 * 60           # dawn and dusk: this long before and after sunrise and sunset

# The picture's kind, from the WMO weather code Open-Meteo gives.
def kind(code, day=True):
    if code in (0, 1):
        return "sun" if day else "moon"
    if code == 2:
        return "partly" if day else "cloud"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 57:
        return "drizzle"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if code >= 95:
        return "thunder"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    return "cloud"


class Weather:
    def __init__(self, lat, lon, fahrenheit=False):
        self.lat = lat
        self.lon = lon
        self.fahrenheit = fahrenheit
        self.temp = None        # degrees C
        self.code = None        # WMO weather code
        self.day = True
        self.got_at = None      # ticks_ms of the last answer
        self.next_fetch = None  # ticks_ms when to ask next (None = now)
        self.sky = None         # twilight or not, worked out every 30 s while the view shows
        self.sky_at = 0

    def due(self):
        return self.next_fetch is None or time.ticks_diff(time.ticks_ms(), self.next_fetch) >= 0

    def woke(self, slept):
        """The mug has slept this many ms, while the ticks stood still: count them in. A due answer
        is asked for after WAKE_MS, when Wi-Fi is back and the glucose has been asked for."""
        now = time.ticks_ms()
        if self.got_at is not None:
            age = time.ticks_diff(now, self.got_at) + slept
            self.got_at = None if age >= FRESH_MS else time.ticks_add(now, -age)
        if self.next_fetch is not None:
            left = time.ticks_diff(self.next_fetch, now) - slept
            self.next_fetch = time.ticks_add(now, max(WAKE_MS, left))

    def fetch(self):
        """Ask Open-Meteo once; on failure try again in 5 minutes. Never raises."""
        response = None
        wait = RETRY_MS
        try:
            response = requests.get(URL % (self.lat, self.lon), timeout=TIMEOUT)
            cgm.heard(response)
            if response.status_code == 200:
                cur = json.loads(response.text)["current"]
                self.temp = float(cur["temperature_2m"])
                self.code = int(cur["weather_code"])
                self.day = bool(cur.get("is_day", 1))
                self.got_at = time.ticks_ms()
                wait = EVERY_MS
                print("weather", self.temp, "C, code", self.code)
            else:
                print("weather: HTTP", response.status_code)
        except Exception as e:
            print("weather error:", repr(e)[:60])
        finally:
            if response is not None:
                response.close()
        self.next_fetch = time.ticks_add(time.ticks_ms(), wait)

    def fresh(self):
        return self.got_at is not None and time.ticks_diff(time.ticks_ms(), self.got_at) < FRESH_MS

    def text(self):
        t = self.temp * 9 / 5 + 32 if self.fahrenheit else self.temp
        n = int(math.floor(t + 0.5))
        return "0" if n == 0 else str(n)

    def twilight(self):
        """True within TWILIGHT_S of sunrise or sunset, from the place and the mug's UTC clock."""
        t = time.time()
        if t < 1000000000:
            t += 946684800                             # ports with a year-2000 epoch
        if t < 1700000000:                             # the clock is not set yet
            return False
        import sun
        local = int(t) + int(self.lon * 240)           # by the sun: noon is at 12:00
        length = sun.day_length(local // 86400, self.lat, self.lon)
        if not 0 < length < 86400:
            return False                               # polar night or midnight sun
        return abs(abs(local % 86400 - 43200) - length / 2) < TWILIGHT_S

    def draw(self, frame, clock=None):
        if self.sky is None or frame - self.sky_at >= 300 or frame < self.sky_at:
            self.sky_at, self.sky = frame, self.twilight()
        what = kind(self.code, self.day)
        draw(frame, what, self.text(), clock, sky(what, self.day, self.sky))


# ---------------------------------------------------------------- the picture
CLOUD = ("....11.....",
         "..11111.11.",
         ".1111111111",
         "11111111111",
         ".111111111.")
BOLT = ("..1", ".1.", "111", ".1.", "1..")
ICON_W = 13              # the picture takes columns 1-13; the temperature the rest (views.degrees)


# The sky behind the picture, four faint colours from the top down.
SKIES = {
    "clear": [0x04101E, 0x061828, 0x0A2236, 0x0E2C44],
    "grey": [0x0A0E14, 0x0E131A, 0x121820, 0x161D26],
    "night": [0x02030A, 0x030512, 0x05081A, 0x080C24],
    "dawn": [0x080A1C, 0x180C1E, 0x2C1218, 0x40200A],
}


def sky(what, day, twilight):
    """The sky's colours: dawn and dusk under an open sky, else night, clear or grey."""
    if twilight and what in ("sun", "moon", "partly"):
        return SKIES["dawn"]
    if not day:
        return SKIES["night"]
    return SKIES["clear" if what in ("sun", "partly") else "grey"]


def _cloud(g, x, y, top, col, under):
    g._glyph(x, y, CLOUD, col)
    g._glyph(x, y, CLOUD[:2], top)                    # lit from above ...
    g._glyph(x, y + 4, (CLOUD[4],), under)            # ... with a darker underside


def _sun(g, cx, cy, r, frame, rays=True):
    for y in range(-r, r + 1):
        for x in range(-r, r + 1):
            if x * x + y * y <= r * r + r:
                g.pyxel.pset(cx + x, cy + y, g.AMBER if x + y > r else 6)   # its far side is deeper
    if not rays:
        return
    long_ = (frame // 6) % 2                           # straight and slanted rays take turns
    for k in range(8):                                # growing longer, so the sun seems to shine
        dx, dy = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))[k]
        d0 = r + 1 if dx and dy else r + 2            # a diagonal step is longer
        n = 2 if k % 2 == long_ else 1
        for d in range(d0, d0 + n):
            g.pyxel.pset(cx + dx * d, cy + dy * d, g.AMBER)


def _moon(g, frame):
    for y in range(-4, 5):
        for x in range(-4, 5):
            if x * x + y * y <= 20 and (x - 2) * (x - 2) + (y + 1) * (y + 1) > 10:
                g.pyxel.pset(6 + x, 8 + y, g.LIGHT)
    for i, (sx, sy) in enumerate(((10, 2), (2, 1), (12, 7), (9, 13), (1, 12))):
        if (frame // 6 + i * 3) % 7 < 5:                # stars twinkle out of step
            g.pyxel.pset(sx, sy, g.WHITE if (frame // 6 + i) % 3 else g.GRAY)


def _falling(g, frame, n, speed, col, wobble=False, x0=2, y0=7):
    """n drops or flakes falling from under the cloud, each in its own column and phase."""
    for k in range(n):
        x = x0 + (k * 7) % 11
        y = y0 + (frame * speed // 4 + k * 7) % (g.H - y0)
        if wobble:
            x += (1, 0, -1, 0)[(frame // 4 + k) % 4]
        g.pyxel.pset(x, y, col)
        if speed >= 4 and y > y0:
            g.pyxel.pset(x, y - 1, col)               # rain falls in streaks


def draw(frame, what, temp, clock=None, colours=None):
    """clock: the time as '14:35', shown small above the temperature, or None. colours: the sky's
    four, from the top down, or None for no sky."""
    import graph as g
    if colours:
        g.set_sky(colours)
        for y in range(g.H):
            g.pyxel.line(g.GRAPH_X, y, g.W - 1, y, g.SKY + y * g.SKY_N // g.H)
    drift = (0, 1, 2, 1)[(frame // 8) % 4]             # clouds sway to and fro
    if what == "sun":
        _sun(g, 7, 8, 3, frame)
    elif what == "moon":
        _moon(g, frame)
    elif what == "partly":
        _sun(g, 8, 5, 2, frame)
        _cloud(g, 1 + drift, 8, g.WHITE, g.LIGHT, g.GRAY)
    elif what == "fog":
        for row in range(3, 15, 3):
            shift = (frame // 3 + row) % 12 if row % 2 else 11 - (frame // 3 + row) % 12
            for x in range(1, ICON_W + 1):
                if (x + shift) % 6 < 4:
                    g.pyxel.pset(x, row, g.LIGHT if row % 2 else g.GRAY)
    else:
        dark = what in ("rain", "thunder")
        if what == "cloud":
            _cloud(g, 3 - drift, 3, g.GRAY, g.GRAY, g.TRACK)
            _cloud(g, 1 + drift, 7, g.WHITE, g.LIGHT, g.GRAY)
        elif dark:
            _cloud(g, 1 + drift, 1, g.LIGHT, g.GRAY, g.TRACK)
        else:
            _cloud(g, 1 + drift, 1, g.WHITE, g.LIGHT, g.GRAY)
        if what == "drizzle":
            _falling(g, frame, 4, 2, g.BLUE)
        elif what == "rain":
            _falling(g, frame, 6, 5, g.BLUE)
        elif what == "snow":
            _falling(g, frame, 7, 1, g.WHITE, True)
        elif what == "thunder":
            _falling(g, frame, 5, 5, g.BLUE)
            if frame % 25 < 4:                           # a flash every 2.5 s
                g._glyph(5, 6, BOLT, 6, 2, 2)
    import views
    views.degrees(ICON_W, temp, g.WHITE, clock)
