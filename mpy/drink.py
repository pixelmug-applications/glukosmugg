# drink.py — the drink's temperature from the mug's own sensor, as one more short view in the
# graph's cycle while there is a warm drink in the mug: a cup with rising steam on the left and
# the temperature on the right, amber while too hot, mint while just right, blue once it has cooled.
# When a hot drink has cooled to just right (RIGHT, or the setting "right") the cycle jumps to this view once ("drink it
# now"), and once more when it cools below COLD ("your coffee got cold").
#
# The sensor is read with the firmware's temp module (temp.read(), degrees C after
# temp.set_unit(temp.CELSIUS)). Firmware before 142 (19 December 2026) reads the wrong ADC pin and
# always gives 125.0; such readings, and anything else outside a drink's range, are ignored, so on
# that firmware the view simply stays away. Nothing is sent anywhere.
#
# The thresholds are first guesses and may need tuning on a real mug: an empty mug reads about
# the room, so only drinks of SHOW_MIN or more count as "a drink in the mug". The sensor feels the
# steel, not the drink: with freshly boiled water it read 10-15 degrees too low (20 Dec 2026).

import time

SAMPLE_MS = 5000      # read the sensor every 5 s
N = 3                 # the shown value is the median of the last three readings
BAD = 125.0           # what temp.read() gives on firmware with the wrong ADC pin
LOWEST, HIGHEST = -20.0, 100.0   # outside this it is not a drink
SHOW_MIN = 30.0       # a warm drink: the view joins the cycle from here ...
HIDE_MIN = 28.0       # ... and leaves it below this
RIGHT = 55            # above this too hot (amber, three wisps of steam), from it down just right (mint);
                      # a setting, since people differ (as shown on the mug: the drink itself is warmer)
REARM_HOT = 3         # the "just right" jump is armed this much above it
COLD = 40.0           # below this cooled (blue, no steam) ...
REARM = 43.0          # ... and the "got cold" jump is armed above this
SLOW = 1.5            # a cooling drink changes less than this per reading (the sensor gives whole
                      # degrees, so one degree at a time is slow); a faster fall is a
                      # drink poured out or topped up with cold water, not one that went cold


class Drink:
    def __init__(self, sensor, fahrenheit=False):
        self.sensor = sensor
        self.fahrenheit = fahrenheit
        self.right = RIGHT      # degrees C, the warmest that is just right
        self.reads = []
        self.temp = None        # degrees C, or None without a usable reading
        self.warm = False       # a warm drink is in the mug: the view is in the cycle
        self.armed = False      # the "got cold" jump
        self.armed_hot = False  # the "just right" jump
        self.jump = False       # set once at each of the two moments; take_jump() clears it
        self.poured = False     # set once when a hot drink has just been poured; take_poured() clears it
        self.next_at = None

    def poll(self):
        """Read the sensor at most every SAMPLE_MS. Never raises."""
        now = time.ticks_ms()
        if self.next_at is not None and time.ticks_diff(now, self.next_at) < 0:
            return
        self.next_at = time.ticks_add(now, SAMPLE_MS)
        try:
            t = float(self.sensor.read())
        except Exception:
            t = None
        self.add(t)

    def woke(self):
        """The mug has slept: start afresh, so an old reading is not compared with a new one."""
        self.add(None)
        self.armed = self.armed_hot = self.jump = self.poured = False
        self.next_at = None

    def add(self, t):
        if t is None or t == BAD or not LOWEST < t < HIGHEST:
            self.reads = []
            self.temp = None
            self.warm = False
            return
        before, was = self.temp, self.warm
        self.reads = (self.reads + [t])[-N:]
        self.temp = sorted(self.reads)[len(self.reads) // 2]
        if self.warm:
            self.warm = self.temp >= HIDE_MIN
        else:
            self.warm = self.temp >= SHOW_MIN
        if self.warm and not was and before is not None:
            self.poured = True              # it was cool a moment ago: not a drink found at start-up
        slow = before is not None and before - self.temp < SLOW
        if self.temp >= self.right + REARM_HOT:
            self.armed_hot = True
        elif self.armed_hot and self.temp <= self.right and (slow or self.temp < COLD):
            self.armed_hot = False          # after a splash of cold milk it waits for a slow reading
            self.jump = self.temp >= COLD
        if self.temp >= REARM:
            self.armed = True
        elif self.armed and self.temp < COLD:
            self.armed = False
            self.jump = self.warm and slow

    def take_poured(self):
        """True once when a warm drink has just been poured into a cool mug (the tea timer)."""
        p = self.poured
        self.poured = False
        return p

    def take_jump(self):
        """True once when the drink has become just right, and once when it has gone cold."""
        j = self.jump
        self.jump = False
        return j

    def text(self):
        t = self.temp * 9 / 5 + 32 if self.fahrenheit else self.temp
        return str(int(t + 0.5))

    def draw(self, frame, clock=None):
        draw(frame, self.temp, self.text(), clock, self.right)


# ---------------------------------------------------------------- the picture
CUP = ("lllllllll..",          # w white, l light, g grey, d dark: lit from the upper left
       "lwllllllggg",
       "lwlllllgg.g",
       "lwlllllgg.d",
       "lwllllggddd",
       "lllllgggd..",
       ".llllggd...",
       "..gggdd....")
CUP_X, CUP_Y = 2, 7
WISPS = {"hot": (2, 5, 8), "warm": (3, 6), "cold": ()}   # steam columns, counted from CUP_X
WAVE = (0, 0, 1, 1, 0, 0, -1, -1)                         # each wisp sways as it rises


def zone(temp, right=RIGHT):
    """'hot', 'warm' or 'cold'."""
    if temp > right:
        return "hot"
    return "warm" if temp >= COLD else "cold"


def draw(frame, temp, txt, clock=None, right=RIGHT):
    """The cup with steam and the temperature; clock: the time as '14:35' above it, or None."""
    import graph as g
    import look
    import views
    z = zone(temp, right)
    col = {"hot": g.AMBER, "warm": g.MINT, "cold": g.BLUE}[z]
    look.tones(CUP_X, CUP_Y, CUP, {"w": g.WHITE, "l": g.LIGHT, "g": g.GRAY, "d": g.TRACK})
    for x in range(CUP_X, CUP_X + 9):                  # the drink's surface
        g.pyxel.pset(x, CUP_Y, col)
    glint = (frame // 2) % 24                          # a glint runs over a drink that is warm
    if glint < 9 and z != "cold":
        g.pyxel.pset(CUP_X + glint, CUP_Y, g.WHITE)
    for k, dx in enumerate(WISPS[z]):
        top = CUP_Y - 6 + (frame // 5 + 2 * k) % 3            # wisps grow and shrink by turns
        for y in range(top, CUP_Y - 1):
            x = CUP_X + dx + WAVE[(y + frame // 2 + 3 * k) % len(WAVE)]
            g.pyxel.pset(x, y, g.GRAY if y < top + 2 else g.LIGHT)
    views.degrees(views.ICON_W, txt, col, clock)
