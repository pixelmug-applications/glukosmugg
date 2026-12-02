# extras.py — the calendar and the humming, drawn on top of the graph:
#   - in December a few snowflakes fall now and then and settle on the bars for a while
#   - on Christmas Eve the face wears a red hat, on Midsummer Eve a crown of flowers
#   - the first 20 minutes of the new year have fireworks (night mode steps aside for them)
#   - after an hour in range the face now and then hums: small notes rise beside it
# Kept apart from graph.py so each module compiles in less memory on the mug. The colour indices
# are graph.py's palette (a test checks that they match).

import micropyxel as pyxel

import clock

W, H = 32, 16
RED, GREEN, WHITE, AMBER, BLUE, PINK, MINT = 2, 4, 8, 10, 11, 13, 14

FPS = 10
SNOW_EVERY = (120 * FPS, 240 * FPS)   # a flurry every 2-4 min ...
SNOW_F = 20 * FPS                     # ... for 20 s
FIRST_SNOW = 5 * FPS
CAP_F = 120 * FPS                     # snow lies on a bar for 2 min
TUNE_EVERY = (180 * FPS, 300 * FPS)   # the face hums every 3-5 min ...
FIRST_TUNE = 10 * FPS                 # ... the first time 10 s after the hour in range
NOTE_F = 24                           # a note rises for 2.4 s
NOTE = (".11", ".1.", "11.", "11.")   # an eighth note
BURST_COLOURS = (RED, AMBER, PINK, MINT, WHITE, BLUE, GREEN)
DIRS = ((2, 0), (-2, 0), (0, 2), (0, -2), (1.4, 1.4), (-1.4, 1.4), (1.4, -1.4), (-1.4, -1.4))

_seed = 4242
_day = None           # cached (day, month, day of month, weekday)
_flakes = []          # [column, row] in graph columns
_caps = {}            # graph column -> frame snow settled on it
_flurry_at = FIRST_SNOW
_flurry_until = 0
_bursts = []          # [x, y, start frame, colour]
_burst_at = 0
_tune = -1000         # frame the latest tune began
_tune_at = None       # frame of the next tune while humming


def _rand(n):
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return (_seed >> 16) % n


def reset():
    global _day, _flurry_at, _flurry_until, _burst_at, _tune, _tune_at
    _day, _flurry_at, _flurry_until, _burst_at, _tune, _tune_at = None, FIRST_SNOW, 0, 0, -1000, None
    del _flakes[:]
    del _bursts[:]
    _caps.clear()


def _put(x, y, rows, col):
    for r in range(len(rows)):
        line = rows[r]
        for c in range(len(line)):
            if line[c] == "1" and 0 <= x + c < W and 0 <= y + r < H:
                pyxel.pset(x + c, y + r, col)


def _date(when):
    """(month, day of month, weekday 0 = Sunday) for when = (local day, minutes)."""
    global _day
    if _day is None or _day[0] != when[0]:
        _, m, d = clock.civil_from_days(when[0])
        _day = (when[0], m, d, clock.weekday(when[0]))
    return _day[1:]


def snowing(when):
    return when is not None and _date(when)[0] == 12


def new_year(when):
    return when is not None and clock.new_year(when[0], when[1])


def snow(frame, tops, x0):
    """Flakes fall now and then and settle on the bars. tops: bar top row per graph column
    (None where empty); x0: the screen column of graph column 0. Drawn behind face and number."""
    global _flurry_at, _flurry_until
    n = len(tops)
    if frame >= _flurry_at:
        _flurry_until = frame + SNOW_F
        _flurry_at = frame + SNOW_EVERY[0] + _rand(SNOW_EVERY[1] - SNOW_EVERY[0])
    if n and frame < _flurry_until and len(_flakes) < 4 and _rand(6) == 0:
        _flakes.append([_rand(n), -1.0])
    for f in _flakes[:]:
        f[1] += 0.25
        if frame % 6 == 0:
            f[0] = max(0, min(n - 1, f[0] + _rand(3) - 1))       # a little drift
        top = tops[f[0]] if f[0] < n and tops[f[0]] is not None else H
        if f[1] >= top - 1:
            _flakes.remove(f)
            if top < H:
                _caps[f[0]] = frame
    for c in list(_caps):
        if frame - _caps[c] > CAP_F:
            del _caps[c]
        elif c < n and tops[c] is not None and tops[c] > 0:
            pyxel.pset(x0 + c, tops[c] - 1, WHITE)
    for f in _flakes:
        if f[1] >= 0:
            pyxel.pset(x0 + f[0], int(f[1]), WHITE)


def dress(x, when):
    """A hat on Christmas Eve, flowers on Midsummer Eve; x is the face's left column. Drawn before
    the face, so the eyes stay on top."""
    if when is None:
        return
    m, d, wd = _date(when)
    if m == 12 and d == 24:
        _put(x, 0, ("11111",), RED)
        pyxel.pset(x + 5, 1, WHITE)                  # the bobble
    elif m == 6 and 19 <= d <= 25 and wd == 5:       # Midsummer Eve: the Friday 19-25 June
        for i, col in enumerate((PINK, GREEN, AMBER, GREEN, WHITE, GREEN, PINK)):
            if x - 1 + i >= 0:
                pyxel.pset(x - 1 + i, 0, col)


def fireworks(frame):
    """Rockets rise and burst all over the display; drawn on top of everything."""
    global _burst_at
    if frame >= _burst_at:
        _bursts.append([3 + _rand(W - 6), 2 + _rand(7), frame,
                        BURST_COLOURS[_rand(len(BURST_COLOURS))]])
        _burst_at = frame + 5 + _rand(10)
    for b in _bursts[:]:
        x, y, start, col = b
        age = frame - start
        if age < 4:                                  # the rocket goes up
            pyxel.pset(x, y + (4 - age) * 2, AMBER)
            continue
        r = (age - 4) / 4
        if r > 2.5:
            _bursts.remove(b)
            continue
        for dx, dy in DIRS:
            if r < 2 or (frame + int(dx)) % 2:       # the sparks fade out
                px, py = int(x + dx * r + 0.5), int(y + dy * r + 0.5)
                if 0 <= px < W and 0 <= py < H:
                    pyxel.pset(px, py, col)


def notes(frame, x, hum):
    """While hum is on, a short tune of three notes rises to the left of the face (x) every
    few minutes."""
    global _tune, _tune_at
    if not hum:
        _tune_at = None
    elif _tune_at is None:
        _tune_at = frame + FIRST_TUNE
    elif frame >= _tune_at:
        _tune = frame
        _tune_at = frame + TUNE_EVERY[0] + _rand(TUNE_EVERY[1] - TUNE_EVERY[0])
    for k in range(3):
        age = frame - _tune - 10 * k
        if 0 <= age < NOTE_F:
            sway = (age // 6) % 2
            _put(x - 4 - sway, 5 - age // 3, NOTE, AMBER if k % 2 else WHITE)
