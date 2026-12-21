# steep.py — the tea timer: off until switched on (3, 4 or 5 minutes, a setting). When the mug
# feels a hot drink poured in (drink.py), a mint ring starts to fill clockwise around the edge of
# the display from the top middle, and the drink view shows the time left instead of the clock.
# When the time is up the ring blinks for two seconds and the drink view comes up once; nothing
# beeps. Pouring the drink out stops it. Counted with the mug's own timer, so a sleep (the power
# button) stops it too.

import time

FLASH_F = 20              # the ring blinks for 2 s when the tea is ready


def _path():
    """The 92 edge pixels of the 32 x 16 display, clockwise from the top middle."""
    return ([(x, 0) for x in range(16, 32)] + [(31, y) for y in range(1, 16)]
            + [(x, 15) for x in range(30, -1, -1)] + [(0, y) for y in range(14, 0, -1)]
            + [(x, 0) for x in range(16)])


class Steep:
    def __init__(self, minutes):
        self.ms = int(minutes) * 60000
        self.since = None       # ticks_ms when the drink was poured, while it steeps
        self.flash = None       # frame the ring began to blink
        self.done = False       # set when the time is up; take_done() clears it
        self.path = _path()

    def start(self):
        self.since, self.flash, self.done = time.ticks_ms(), None, False

    def stop(self):
        self.since = None

    def running(self):
        return self.since is not None

    def progress(self):
        return min(1.0, time.ticks_diff(time.ticks_ms(), self.since) / self.ms)

    def left(self):
        """The time left as '3:59'."""
        s = max(0, (self.ms - time.ticks_diff(time.ticks_ms(), self.since) + 999) // 1000)
        return "%d:%02d" % (s // 60, s % 60)

    def take_done(self):
        """True once when the tea is ready."""
        d, self.done = self.done, False
        return d

    def draw(self, frame):
        import graph as g
        if self.since is not None:
            p = self.progress()
            if p >= 1.0:
                self.since, self.flash, self.done = None, frame, True
            else:
                n = int(p * len(self.path))
                for x, y in self.path[:n]:
                    g.pyxel.pset(x, y, g.MINT)
                x, y = self.path[n]
                g.pyxel.pset(x, y, g.WHITE if frame % 4 < 2 else g.MINT)   # the moving tip
                return
        if self.flash is not None:
            f = frame - self.flash
            if f >= FLASH_F:
                self.flash = None
            elif f % 6 < 3:
                for x, y in self.path:
                    g.pyxel.pset(x, y, g.WHITE if f % 12 < 6 else g.MINT)
