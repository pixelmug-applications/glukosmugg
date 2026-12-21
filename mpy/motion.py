# motion.py — the mug's motion sensor (g_sensor) and particle engine (pixel_dust):
#   - a tap (knocking on the mug, or setting it down) shows the weather and the time in range by
#     turns (graph.skip)
#   - tipping the mug to drink turns the top of the curve into sand: it jumps up, pours toward
#     the low side and piles up in the valleys between the bars; when the mug has stood upright
#     for a moment the sand goes and the bars grow back
# The face and number stay on top all the while. Without the sensor (older firmware) nothing
# happens. Kept apart from graph.py so each module compiles in less memory on the mug.

TILT_Z = 0.8          # tipped more than about 37 degrees from upright starts the sand ...
UPRIGHT_Z = 0.95      # ... and within about 18 degrees of upright ...
SETTLE_F = 15         # ... for 1.5 s ends it
TAP_GAP_F = 5         # taps closer together than 0.5 s count once
GRAIN_ROWS = 4        # the top 4 pixels of each bar become sand: at most 29 x 4 = 116 grains
CAPACITY = 128        # pixel_dust's limit
FORCE = 12.8          # g -> pixel_dust acceleration
SCALE = 8
ELASTICITY = 160


class Motion:
    def __init__(self):
        self.gs = None
        self.sign = 0         # +1 or -1: the sign of z while upright, from the first reading
        self.ax, self.az = 0.0, 1.0
        self.state = 0        # 0 none, 1 tipped (grains wanted), 2 pouring, 3 over
        self.upright = 0      # frames upright while pouring
        self.taps = 0         # taps not yet handled
        self.last_tap = -100
        self.dust = None
        self.snap = None
        try:
            import g_sensor
            if g_sensor.init():
                self.gs = g_sensor
        except Exception as e:
            print("motion off:", repr(e)[:40])

    def poll(self, frame):
        """Read the sensor once per frame: taps, and whether the mug is tipped."""
        gs = self.gs
        if gs is None or gs.is_ready() != gs.STATUS_OK:
            return
        try:
            ax, _, az = gs.get_accel()
        except RuntimeError:
            return            # no snapshot this frame
        if not self.sign:
            if abs(az) < 0.9:
                return        # wait for the mug to stand still and upright once
            self.sign = 1 if az > 0 else -1
        self.ax, self.az = ax * self.sign, az * self.sign
        tap = gs.poll_events() & gs.EVENT_TAP
        if self.state == 0:
            if self.az < TILT_Z:
                self.state, self.upright = 1, 0
            elif tap and frame - self.last_tap >= TAP_GAP_F:
                self.taps += 1
        elif self.state in (1, 2):
            self.upright = self.upright + 1 if self.az > UPRIGHT_Z else 0
            if self.upright >= SETTLE_F:
                self.state = 3
        if tap:
            self.last_tap = frame   # the tap of setting the mug down after a drink counts for nothing

    def take_taps(self):
        n, self.taps = self.taps, 0
        return n

    def pouring(self):
        return self.state in (1, 2)

    def over(self):
        """True once when the sand has gone; the graph then grows its bars back."""
        if self.state != 3:
            return False
        self.state = 0
        if self.dust is not None:
            n = self.dust.alive_snapshot(self.snap)
            for i in range(0, n * 4, 4):
                self.dust.despawn(self.snap[i])
            self.dust.clear_obstacles()
        return True

    def _fill(self, g, tops):
        """The top of each bar becomes grains in its own colour, thrown up a little; the rest of
        the bar and the countdown column are obstacles the sand piles up on."""
        if self.dust is None:
            import pixel_dust
            self.dust = pixel_dust.PixelDust(g.W, g.H, CAPACITY, SCALE, ELASTICITY)
            self.snap = bytearray(CAPACITY * 4)
        d = self.dust
        for y in range(g.H):
            d.set_obstacle(0, y)
        for c in range(len(tops)):
            top = tops[c]
            if top is None:
                continue
            x = g.GRAPH_X + c
            for y in range(top + GRAIN_ROWS, g.H):
                d.set_obstacle(x, y)
            for y in range(top, min(top + GRAIN_ROWS, g.H)):
                try:
                    # the upper two in the edge's bright colour: the fill below it is dark
                    d.spawn(x, y, g._rand(49) - 24, -10 - g._rand(30), g.pyxel.pget(x, top if y < top + 2 else y))
                except OSError:
                    pass
        self.state = 2

    def pour(self, cols):
        """Draw this frame's sand over the bars graph has just drawn from cols."""
        import graph as g
        tops = [None if v is None else g._row(v) for v in cols]
        if self.state == 1:
            try:
                self._fill(g, tops)
            except Exception as e:      # no pixel_dust, or no memory for it: no sand from now on
                print("sand off:", repr(e)[:40])
                self.state, self.gs = 0, None
                return
        for c in range(len(tops)):      # the bars have lost their tops: those are the sand now
            top = tops[c]
            if top is not None:
                for y in range(top, min(top + GRAIN_ROWS, g.H)):
                    g.pyxel.pset(g.GRAPH_X + c, y, g.BG)
        self.dust.iterate(self.ax * FORCE, self.az * FORCE, 0.0)
        s = self.snap
        n = self.dust.alive_snapshot(s)
        for i in range(0, n * 4, 4):
            g.pyxel.pset(s[i + 1], s[i + 2], s[i + 3])
