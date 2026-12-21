# sun.py — the length of the day at a chosen place, anywhere in the world, and how much longer or
# shorter it is than yesterday; shown under the time in range. Worked out on the mug, no network.
# Imported only when it is switched on in the settings.
#
# The mug's floats are 32-bit, so the days are counted as whole numbers and reduced to an angle with
# integer arithmetic; that keeps the length of the day right to about a second.

import math

J2000 = 10957            # 2000-01-01 as days since 1970-01-01
RISE = -0.833            # the sun's height at sunrise: refraction and half its width
DEG = math.pi / 180
AMBER, BLUE, WHITE = 10, 11, 8    # graph.py's palette
CLOCK_F = 20             # the row under the time in range: the clock for 2 s, ...
LENGTH_F = 20            # ... the length of the day for 2 s, then the change since yesterday


def _sun(n, frac):
    """Sin and cos of the sun's declination, n days and a fraction after noon UTC on 2000-01-01
    (the Astronomical Almanac's short formula)."""
    mean = (2804600000 + 9856474 * n) % 3600000000 / 1e7 + 0.9856474 * frac
    g = ((3575280000 + 9856003 * n) % 3600000000 / 1e7 + 0.9856003 * frac) * DEG
    lam = (mean + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) * DEG
    s = math.sin(23.436 * DEG) * math.sin(lam)
    return s, math.sqrt(1 - s * s)


def day_length(day, lat, lon):
    """Seconds from sunrise to sunset on a local day (days since 1970-01-01); 0 in the polar
    night, 86400 under the midnight sun."""
    s, c = _sun(day - J2000, -lon / 360)
    up = (math.sin(RISE * DEG) - math.sin(lat * DEG) * s) / max(1e-6, math.cos(lat * DEG) * c)
    if up >= 1:
        return 0
    if up <= -1:
        return 86400
    return 2 * math.acos(up) / DEG * 240


class Light:
    """The length of the day and how much longer or shorter it is than yesterday."""

    def __init__(self, lat, lon):
        self.lat = lat
        self.lon = lon
        self.day = None
        self.length = 0          # seconds
        self.change = 0          # seconds since yesterday
        self.turned = False      # the first day that is longer again

    def set_day(self, day):
        if day == self.day:
            return
        self.day = day
        three = [day_length(day - k, self.lat, self.lon) for k in (0, 1, 2)]
        self.length = three[0]
        self.change = int(math.floor(three[0] - three[1] + 0.5))
        self.turned = three[0] > three[1] and three[1] <= three[2] and three[1] > 0

    def length_text(self):
        m = int(self.length / 60 + 0.5)
        return "%dh%02d" % (m // 60, m % 60)

    def change_text(self):
        """'+5:20' in minutes and seconds; whole minutes from ten and up, which only happens
        near the polar circles."""
        n = abs(self.change)
        sign = "-" if self.change < 0 else "+"
        if n >= 600:
            return "%s%d'" % (sign, (n + 30) // 60)
        return "%s%d:%02d" % (sign, n // 60, n % 60)

    def row(self, frame):
        """What stands under the time in range, frame frames into that view: None for the clock,
        else (text, colour, True with a small sun before it)."""
        if frame < CLOCK_F:
            return None
        if frame < CLOCK_F + LENGTH_F:
            return self.length_text(), AMBER, True
        col = BLUE if self.change < 0 else AMBER
        if self.turned and frame % 6 < 3:
            col = WHITE              # it glitters on the day the light turns
        return self.change_text(), col, False
