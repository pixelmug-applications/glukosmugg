# newyear.py — New Year on the mug, at midnight on 31 December in local time:
#   23:59:50  the countdown: each second a digit as tall as the display slams in white, a shock
#             wave rings out behind it, and a fuse along the bottom row burns down throwing sparks;
#             the colours climb from blue through mint and gold to red, and the last three shake
#   00:00     the display flashes white, last year rolls over to the new one like an odometer and a
#             salvo of bursts goes off; for YEAR_MIN minutes the new year stands in tall gold digits
#             behind the fireworks, lit up by each burst, with a glint sweeping across
#   00:02     the graph is back, with rockets now and then on top of it until 00:20
# Night mode steps aside for all of it. A small particle engine: rockets rise with a trail and
# burst as a peony, ring, double ring, gold willow, crackle or palm; the sparks slow down, fall
# and fade. demo() tries the whole show out at once (the settings page's button), and on New Year's
# Day the first tap does, for those who slept (graph.py); a tap ends it.
# Kept apart from graph.py and extras.py so each module compiles in less memory on the mug. The
# colour indices are graph.py's palette (a test checks that they match).

import math

import micropyxel as pyxel

import clock

W, H = 32, 16
FPS = 10
RED, GREEN, WHITE, AMBER, BLUE, PINK, MINT = 2, 4, 8, 10, 11, 13, 14
BURST_COLOURS = (RED, AMBER, PINK, MINT, WHITE, BLUE, GREEN)

GOLD, EMBER, GRAY, LIGHT = 6, 7, 9, 12   # graph.py's high-zone yellow and its dim brown are gold and embers
YEAR_MIN = 2              # minutes the new year fills the display
G = 0.07                  # gravity on sparks, pixels per frame per frame
G_ROCKET = 0.15
MAX_SPARKS = 100          # the mug has little memory; each spark is a small list
RING = tuple((math.cos(2 * math.pi * k / 16), math.sin(2 * math.pi * k / 16)) for k in range(16))
# Every other and every fourth direction. MicroPython cannot slice a tuple with a step (RING[::2]
# raises NotImplementedError on the mug), so these are built once by index.
HALF = tuple(RING[k] for k in range(0, 16, 2))
CRACKLE = tuple(RING[k] for k in range(1, 16, 2)) + tuple(RING[k] for k in range(0, 16, 4))
SHOW_GAP = (12, 25)       # frames between rockets over the graph ...
FINALE_GAP = (3, 7)       # ... and in front of the year
SALVO_EVERY = 120 * FPS   # over the graph a salvo of five every 2 minutes
SALVO = ((6, 5, 1), (26, 5, 2), (16, 4, 0), (10, 9, 3), (22, 9, 5))   # x, y, kind

_sparks = []              # [x, y, vx, vy, age, life, colour, kind]: kind 0 plain, 1 willow, 2 crackle
_rockets = []             # [x, y, vx, vy, kind, trail]
_flashes = []             # [x, y, age]
_count = None             # (seconds left, frame that second began)
_ny = None                # (frame, year) the new year began on the display
_lit = -100               # frame of the latest burst: it lights up the year behind it


def _p(x, y, col):
    x, y = int(x + 0.5), int(y + 0.5)
    if 0 <= x < W and 0 <= y < H:
        pyxel.pset(x, y, col)


def _spark(x, y, vx, vy, life, col, kind=0):
    if len(_sparks) < MAX_SPARKS:
        try:
            _sparks.append([x, y, vx, vy, 0, life, col, kind])
        except MemoryError:
            pass                                      # no room: one spark fewer


def burst(x, y, kind=None):
    """A shell bursting at (x, y): 0 peony, 1 ring, 2 double ring, 3 willow, 4 crackle, 5 palm."""
    if kind is None:
        kind = _rand(6)
    global _lit
    col = BURST_COLOURS[_rand(len(BURST_COLOURS))]
    _flashes.append([x, y, 0])
    _lit = _frame_now
    if kind == 0:
        for c, s in RING:
            v = 0.8 + _rand(35) / 100
            _spark(x, y, c * v, s * v, 11 + _rand(4), col)
    elif kind == 1:
        for c, s in RING:
            _spark(x, y, c * 1.1, s * 1.1, 11, col)
    elif kind == 2:
        inner = BURST_COLOURS[(BURST_COLOURS.index(col) + 3) % len(BURST_COLOURS)]
        for c, s in HALF:
            _spark(x, y, c * 0.55, s * 0.55, 10, inner)
        for c, s in RING:
            _spark(x, y, c * 1.15, s * 1.15, 12, col)
    elif kind == 3:
        for c, s in RING:
            _spark(x, y, c * 0.8, s * 0.8 - 0.15, 22 + _rand(5), GOLD, 1)
    elif kind == 4:
        for c, s in CRACKLE:
            v = 0.7 + _rand(40) / 100
            _spark(x, y, c * v, s * v, 12 + _rand(4), col, 2)
    else:
        turn = _rand(16)
        for a in range(6):
            c, s = RING[(turn + a * 16 // 6) % 16]
            for j in range(3):
                v = 0.6 + 0.25 * j
                _spark(x, y, c * v, s * v, 14, WHITE if j == 2 else col)


def launch(x=None, kind=None):
    """A rocket rising from the bottom to burst 3-8 rows from the top."""
    if x is None:
        x = 4 + _rand(W - 8)
    top = 3 + _rand(6)
    vy = -math.sqrt(2 * G_ROCKET * (H - 1 - top))
    _rockets.append([x, H - 1.0, (_rand(31) - 15) / 100, vy, kind, []])


_frame_now = 0


def _step(frame):
    """Move and draw this frame's rockets, flashes and sparks."""
    global _frame_now
    _frame_now = frame
    for r in _rockets[:]:
        r[5] = ([(r[0], r[1])] + r[5])[:3]
        r[0] += r[2]
        r[1] += r[3]
        r[3] += G_ROCKET
        if r[3] >= -0.15:
            _rockets.remove(r)
            burst(r[0], r[1], r[4])
            continue
        for k, (tx, ty) in enumerate(r[5]):
            _p(tx, ty, (GOLD, EMBER, EMBER)[k])
        _p(r[0], r[1], WHITE if frame % 2 else AMBER)
        if _rand(3) == 0:
            _spark(r[0], r[1] + 1, (_rand(21) - 10) / 40, 0.2, 3, EMBER)
    for f in _flashes[:]:
        x, y, age = f
        if age == 0:
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                _p(x + dx, y + dy, WHITE)
        elif age == 1:
            _p(x, y, WHITE)
        else:
            _flashes.remove(f)
        f[2] += 1
    for s in _sparks[:]:
        s[4] += 1
        age, life, col, kind = s[4], s[5], s[6], s[7]
        if age > life:
            _sparks.remove(s)
            continue
        px, py = s[0], s[1]
        drag = 0.92 if kind == 1 else 0.86
        s[2] *= drag
        s[3] = s[3] * drag + G
        s[0] += s[2]
        s[1] += s[3]
        t = age / life
        if kind == 2 and t > 0.55:                    # crackle: each spark pops and twinkles
            if _rand(3):
                _p(s[0], s[1], WHITE if _rand(2) else AMBER)
            continue
        if kind == 1 and age > 1:
            _p(px, py, EMBER)                         # the willow leaves a drooping trail
        if t > 0.7:
            col = EMBER if col in (GOLD, AMBER) else GRAY
            if t > 0.88 and (frame + age) % 2:
                continue                              # the last sparks flicker out
        _p(s[0], s[1], col)


def fireworks(frame, finale=False):
    """Rockets rise and burst; finale: thick and fast, in front of the year. Drawn on top."""
    global _burst_at
    quiet = _ny is not None and frame - _ny[0] < INTRO_F     # the salvo comes first
    if not quiet and frame >= _burst_at:
        gap = FINALE_GAP if finale else SHOW_GAP
        launch()
        if finale and _rand(3) == 0:
            launch()                                  # two at once now and then
        _burst_at = frame + gap[0] + _rand(gap[1] - gap[0])
    if not finale and frame % SALVO_EVERY == 0:
        for x, y, kind in SALVO:
            burst(x, y, kind)
    _step(frame)


GOLDS = [0x785C10, 0x8B6C14, 0x9F7C18, 0xB28D1D, 0xC69E21]


def _glows():
    """The year's gold by glow level 0 (dim) .. 6 (white): five shades of its own after graph.py's
    colours, then gold and white."""
    import graph as g
    base = g.FREE
    pyxel.set_palette(GOLDS, base)
    return (base, base + 1, base + 2, base + 3, base + 4, GOLD, WHITE)


def _big(x, y, ch, col, glint=None, top=0, bottom=H, glows=None):
    """A digit of graph.py's font, two pixels wide and three high per font pixel (6 x 15), only
    rows top .. bottom-1. col: a colour, or for the year a glow level 1 .. 6 as a float, shaded
    brighter at the top (glows: _glows()), with a white glint column at glint."""
    import graph as g
    rows = g.FONT[ch]
    for r in range(5):
        for c in range(3):
            if rows[r][c] != "1":
                continue
            for yy in range(3):
                py = y + r * 3 + yy
                if not top <= py < bottom:
                    continue
                for xx in range(2):
                    px = x + c * 2 + xx
                    if type(col) is float:
                        k = min(6, max(0, int(col) + (1 if r < 2 else (-1 if r > 2 else 0))))
                        out = WHITE if glint is not None and 0 <= px + py // 3 - glint < 2 else glows[k]
                    else:
                        out = col
                    _p(px, py, out)


def countdown(frame, left):
    """left (10 .. 1): a digit as tall as the display, a shock wave behind it and a fuse burning
    down along the bottom row."""
    global _count, _ny
    import graph as g
    _ny = None
    if _count is None or _count[0] != left:
        _count = (left, frame)
    f = frame - _count[1]                              # frames into this second
    red = left <= 3
    hue = BLUE if left > 7 else (MINT if left > 5 else (GOLD if left > 3 else RED))
    if 1 <= f < 6:                                    # the shock wave, outside the digits
        r = 5 + f * 3
        for c, s in RING:
            _p(15.5 + c * r, 7 + s * r * 0.6, hue if f < 4 else GRAY)
    txt = str(left)
    x = (W - (len(txt) * 7 - 1)) // 2
    if red and f < 3:
        x += (1, -1, 1)[f]                              # it shakes
    col = WHITE if f < 2 else (hue if f < 7 else (EMBER if hue in (RED, GOLD) else GRAY))
    for ch in txt:
        _big(x, 0, ch, col)
        x += 7
    end = int(W * (left - f / 10) / 10)               # the fuse burns a tenth of its length a second
    for x in range(end):
        _p(x, H - 1, EMBER)
    _p(end, H - 1, WHITE if frame % 2 else GOLD)      # the flame
    for _ in range(2 if left > 1 else 4):
        _spark(end, H - 2, (_rand(21) - 10) / 20, -0.5 - _rand(50) / 100, 4 + _rand(3), GOLD)
    _step(frame)


INTRO_F = 22              # flash, last year, the roll-over, then the salvo


def _year(frame, new):
    """The new year: a white flash, last year rolling over to the new one, a salvo, then the year
    in tall gold digits with a glint sweeping across. Fireworks are drawn after it, in front."""
    global _ny, _count
    _count = None
    if _ny is None or _ny[1] != new:
        _ny = (frame, new)
        del _sparks[:]
        del _rockets[:]
    f = frame - _ny[0]
    if f < 4:
        pyxel.cls((WHITE, WHITE, LIGHT, GRAY)[f])
        return
    old, txt = str(new - 1), str(new)
    x0 = (W - 27) // 2
    roll = 0 if f < 10 else min(H, (f - 10) * 3)       # the digits that change roll up
    glint = (frame * 2) % 90 - 30 if f >= INTRO_F else None
    glow = float(max(1, 6 - (frame - _lit))) if f >= INTRO_F else None   # each burst lights it up
    glows = _glows()
    for i in range(4):
        x = x0 + i * 7
        if old[i] == txt[i]:
            _big(x, 0, txt[i], glow if glow else WHITE, glint, 0, H, glows)
        else:
            _big(x, -roll, old[i], WHITE, None, 0, H)
            _big(x, H - roll, txt[i], glow if glow else GOLD, glint, 0, H, glows)
    if f == INTRO_F:
        for x, y, kind in SALVO:
            burst(x, y, kind)


# ---------------------------------------------------------------- when
COUNT_F = 10 * FPS
YEAR_F = 40 * FPS         # the try-out shows the year for 40 s ...
DEMO_F = COUNT_F + YEAR_F + 20 * FPS   # ... then 20 s of rockets over the graph

left = None               # 10 .. 1 during the last seconds of the year (main sets it), else None
_demo = None              # (frame, year) while the show is tried out
_seed = 2027
_burst_at = 0


def _rand(n):
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return (_seed >> 16) % n


def reset():
    global _count, _ny, _lit, _burst_at
    _count, _ny, _lit, _burst_at = None, None, -100, 0
    del _sparks[:]
    del _rockets[:]
    del _flashes[:]


def new_year(when):
    """The first 20 minutes of the new year: fireworks."""
    return when is not None and clock.new_year(when[0], when[1])


def year_shown(when):
    """The new year's first YEAR_MIN minutes: the year fills the display."""
    return new_year(when) and when[1] < YEAR_MIN


def demo(frame, year):
    """Try out the show now: the countdown, the year and the fireworks, DEMO_F frames in all."""
    global _demo
    reset()
    _demo = (frame, year)


def stop(frame):
    """A tap ends the try-out, but not in its first two seconds: people often knock twice."""
    global _demo
    if _demo is not None and frame - _demo[0] >= 2 * FPS:
        _demo = None
        reset()


def trying(frame):
    """True while the show is tried out."""
    global _demo
    if _demo is not None and frame - _demo[0] >= DEMO_F:
        _demo = None
    return _demo is not None


def party(frame, when):
    """The countdown or the new year filling the display, when it is time (or tried out): draws
    them and returns True; otherwise False and draws nothing."""
    n, year = left, None
    if trying(frame):
        d = frame - _demo[0]
        n = 10 - d // FPS if d < COUNT_F else None
        year = _demo[1] if COUNT_F <= d < COUNT_F + YEAR_F else None
    elif year_shown(when):
        year = clock.civil_from_days(when[0])[0]
    if n:
        pyxel.cls(0)
        countdown(frame, n)
        return True
    if year:
        pyxel.cls(0)
        _year(frame, year)
        fireworks(frame, True)
        return True
    return False


def rockets(frame, when):
    """True while rockets go over the graph: the first 20 minutes of the year, or the try-out."""
    return new_year(when) or trying(frame)
