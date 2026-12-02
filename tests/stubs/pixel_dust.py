# Stand-in for the mug's pixel_dust: grains on a grid that step one cell per iterate() along the
# stronger pull, when that cell is free. Enough to test that sand appears, moves and goes.


class PixelDust:
    BOUND_BOUNCE, BOUND_CLAMP = 0, 1

    def __init__(self, w, h, capacity, scale, elasticity=128, sort=False, seed=0x12345678):
        if not (w > 0 and h > 0 and 0 <= capacity <= 128 and 1 <= scale <= 255):
            raise ValueError("bad parameters")
        self.w, self.h, self.cap = w, h, capacity
        self.walls = set()
        self.grains = {}            # id -> [x, y, colour]
        self.next_id = 0

    def set_obstacle(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.walls.add((x, y))

    def clear_obstacles(self):
        self.walls.clear()

    def _taken(self, x, y):
        return (x, y) in self.walls or any(g[0] == x and g[1] == y for g in self.grains.values())

    def spawn(self, x, y, vx, vy, colour):
        if not (0 <= x < self.w and 0 <= y < self.h):
            raise ValueError("out of range")
        if len(self.grains) >= self.cap or self._taken(x, y):
            raise OSError("occupied or full")
        self.next_id = (self.next_id + 1) % 256
        self.grains[self.next_id] = [x, y, max(0, min(255, colour))]
        return self.next_id

    def despawn(self, pid):
        return self.grains.pop(pid, None) is not None

    def alive_count(self):
        return len(self.grains)

    def iterate(self, ax, ay, az=0.0):
        dx = (ax > 0) - (ax < 0) if abs(ax) >= abs(ay) else 0
        dy = (ay > 0) - (ay < 0) if abs(ay) > abs(ax) else 0
        for g in self.grains.values():
            x, y = g[0] + dx, g[1] + dy
            if 0 <= x < self.w and 0 <= y < self.h and not self._taken(x, y):
                g[0], g[1] = x, y

    def alive_snapshot(self, buf):
        if len(buf) < 4 * len(self.grains):
            raise ValueError("buffer too small")
        for i, (pid, g) in enumerate(self.grains.items()):
            buf[4 * i:4 * i + 4] = bytes((pid, g[0], g[1], g[2]))
        return len(self.grains)

    def deinit(self):
        self.grains.clear()
