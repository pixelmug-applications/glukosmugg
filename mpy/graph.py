# graph.py — the 32x16 glucose "VU meter": dark background, one bar per column (6 h of
# readings in columns 1-31), and at the top a small face plus the current value. Column 0 is a
# faint bar with a light tip that rises until the mug next asks Dexcom for a value.
#
# The face's mouth shows where the value is (a smile in range, a straight mouth high, a frown
# low), drawn in skin colour; its eyes, blue, green or brown (a setting), look up while glucose
# rises and down while it falls. With a stale value the whole face turns grey.
#
# It is animated at the loop's 10 frames per second:
#   - the face blinks and now and then glances sideways; its eyes glide to the trend row
#   - with a stale value it sleeps: closed eyes and a small grey "z" rising beside it
#   - when a new value brings glucose back into range it winks, with a short sparkle
#   - a new value slides the curve into place and the newest bar grows up from the bottom
#   - the curve is a bright edge over a fill that fades out downward. A row is about 0.7 mmol/L,
#     so the pixel above each bar glows by how far the value has come toward the next row
#   - one view slides into the next over half a second (look.py)
#   - the newest top point breathes slowly
#   - every 30 s the graph gives way for 4 s to a large number with a trend arrow and the time
#     of day under it, and next time to the share of the graph's 6 hours that was in range
#   - every few minutes a small pink critter walks along the top of the curve, in front of the
#     face and number: it jumps up steep steps, sleds down steep slopes, rests, waves to the
#     face, and on the day after a good day meets a friend (critter.py)
#   - after two hours in range the face puts on brown sunglasses for half a minute
#   - a tap on the mug shows the drink, the weather and the time in range by turns; tipping it to drink pours the top of the
#     curve out as sand while the face gapes (motion.py)
#   - at night (night mode, by default 22-07 local time at 40 %) the display dims, the face moves slower and yawns, and
#     in the morning it wakes with a big yawn and a few rays of sun; with the night clock on
#     (a setting) the night shows a dimmed clock with the glucose value under it instead
#   - after an hour in range it hums now and then; snow in December, a hat on Christmas Eve,
#     flowers on Midsummer Eve (extras.py); at New Year a countdown, the new year behind fireworks
#     and rockets over the graph until 00:20 (newyear.py)
#   - the two rightmost columns are a forecast, in greys so it never looks measured: faint
#     ghost bars with a light-grey top where the slope of the last 20 minutes leads in 10 and
#     20 minutes, blinking by turns (forecast.py)
#   - with weather switched on, a third short view shows the weather at a chosen place: an
#     animated sun, moon, clouds, fog, rain, snow or thunder and the temperature (weather.py)
#   - while there is a warm drink in the mug (and the firmware reads its sensor), one more short
#     view shows a steaming cup and the drink's temperature; it jumps in once when the drink is
#     just right and once when it has gone cold (drink.py)
#   - with the length of the day switched on, the row under the time in range shows the clock, the
#     day's length and how much longer or shorter it is than yesterday by turns (sun.py)
#   - with two people the graph switches between them with a small letter in the corner, and the
#     night clock shows both values; the countdown bar turns amber while a backup source is used
# None of it is an alarm: the mug has no alarms, and nothing flashes for a low value.

import math

import micropyxel as pyxel

import critter
import extras
import clock
import forecast
import look
import views

W, H = 32, 16
MGDL_PER_MMOL = 18.0182
Y_LO = 3.0 * MGDL_PER_MMOL   # bottom of the scale, 54 mg/dL
Y_HI = 13.0 * MGDL_PER_MMOL  # top of the scale, 234 mg/dL
STALE_MIN = 16
TREND_MIN = 10          # compare with a reading at least this many minutes older
TREND_RATE = 1.0        # mg/dL per minute; Dexcom calls anything slower "flat"

# 0 bg, 1 band, 2 low, 3 lowDim, 4 inrange, 5 inrangeDim, 6 high, 7 highDim, 8 white, 9 gray, 10 amber,
# 11 blue (Bluetooth connected), 12 light grey (time to the next value), 13 pink (the critter),
# 14 mint (its friend), 15 near-black grey (the forecast's ghost bars, unlike any measured value)
BASE = [0x0A0A0E, 0x0E2E16, 0xFF3C3C, 0xF0B48C, 0x3CDC5A, 0x3C8CFF, 0xFAC828, 0x8A4622,
        0xF5F5F5, 0x787878, 0xFF9500, 0x3C8CFF, 0xB4B4B4, 0xFF8FB0, 0x64E6D2, 0x24242A]
BG, BAND, RED, SKIN, EYE, SHADES_COL = 0, 1, 2, 3, 5, 7
WHITE, GRAY, AMBER, BLUE, LIGHT, PINK, MINT, GHOST = 8, 9, 10, 11, 12, 13, 14, 15
EYES = (0x3C8CFF, 0x3CDC5A, 0xC47A3A)   # blue, green, brown: EYE is set to one of them
GRAPH_X = 1             # the graph's first column; column 0 holds the countdown bar
FORECAST_W = 2          # the last two columns hold the forecast ...
DATA_W = W - GRAPH_X - FORECAST_W   # ... and the 6 hours of readings the 29 before them

ZONES = ("low", "inrange", "high")
FILL = (0.07, 0.13, 0.21, 0.31, 0.44)   # the fill, from the bottom up, as parts of the zone's colour
GRAD_STEPS = len(FILL)
GRAD = len(BASE)        # shade k of zone i is index GRAD + i * GRAD_STEPS + k
PULSE = GRAD + len(ZONES) * GRAD_STEPS   # the newest top point; its colour changes every frame
EDGES = (0.08, 0.2, 0.42, 0.7)           # the pixel above a bar: a fifth, two fifths ... of a row
EDGE = PULSE + 1        # edge k of zone i is index EDGE + i * len(EDGES) + k
TRACK = EDGE + len(ZONES) * len(EDGES)   # the countdown bar under its tip, and shadows in pictures
TRACK_AMBER = TRACK + 1                  # the same while a backup source is used
SKY = TRACK + 2         # four colours from the top down behind the weather, set by set_sky
SKY_N = 4


def _mix(a, b, t):
    out = 0
    for shift in (16, 8, 0):
        ca, cb = (a >> shift) & 255, (b >> shift) & 255
        out |= int(ca + (cb - ca) * t + 0.5) << shift
    return out


def _gradient(parts):
    return [_mix(BASE[BG], BASE[full], t) for full in (2, 4, 6) for t in parts]   # red, green, yellow


PALETTE = (BASE + _gradient(FILL) + [BASE[4]] + _gradient(EDGES)
           + [0x3C3C42, 0x5A3400] + [BASE[BG]] * SKY_N)

FONT = {
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"),
    "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "111"),
    ".": ("0", "0", "0", "0", "1"),
    "-": ("000", "000", "111", "000", "000"),
    "%": ("101", "001", "010", "100", "101"),
    ":": ("0", "1", "0", "1", "0"),
    "+": ("000", "010", "111", "010", "000"),
    "'": ("1", "1", "0", "0", "0"),
    "h": ("100", "100", "111", "101", "101"),
}

ARROWS = {   # 5 x 7, for the large-number view
    1: ("..1..", ".111.", "1.1.1", "..1..", "..1..", "..1..", "..1.."),
    0: (".....", "..1..", "...1.", "11111", "...1.", "..1..", "....."),
    -1: ("..1..", "..1..", "..1..", "..1..", "1.1.1", ".111.", "..1.."),
}
ZZZ = ("111", ".1.", "111")
KINDS = {"critter": PINK, "sled": AMBER, "friend": MINT, "heart": RED}
SHADES = ("11111", "11.11")   # sunglasses over the eye rows 1-2
YAWN = (".111.", ".111.")     # an open mouth


# Behind the face and number the graph shows through a dark panel. "See-through" is how much of
# the graph's brightness remains there: 40 % by default, 0 % is a black panel, 100 % no panel.
# The shaded colours are a second copy of the palette, rebuilt when the setting changes.
SEE_THROUGH = 40              # percent, default
SHADE = len(PALETTE)          # colour i behind the panel is index SHADE + i
_see_through = None

# Timing, in frames (the main loop runs at 10 fps).
FPS = 10
SLIDE_F = 8             # a new value slides in over 0.8 s
GRAPH_F = 30 * FPS      # the graph shows for 30 s ...
VIEW_F = 4 * FPS        # ... then the large number or the time in range for 4 s
LIGHT_F = 2 * FPS       # the time in range stays 2 s longer when it also shows the day's length
BREATH_F = 30           # the newest top point breathes once every 3 s
WINK_F = 20             # wink and sparkle for 2 s
SHADES_F = 30 * FPS     # sunglasses for 30 s ...
SHADES_MIN = 120        # ... after this many minutes in range
HUM_MIN = 60            # it hums after this many minutes in range
YAWN_F = 15             # a yawn lasts 1.5 s
WAKE_F = 30             # the morning wake-up lasts 3 s
NIGHT_BRIGHT = 40       # brightness at night, percent (a setting)


def _shaded(rgb, pct):
    r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
    return ((r * pct // 100) << 16) | ((g * pct // 100) << 8) | (b * pct // 100)


_bright = 100           # percent; lower at night
_night_bright = NIGHT_BRIGHT


def _lit(rgb):
    return _shaded(rgb, _bright)


def _apply_palette():
    pyxel.set_palette([_lit(c) for c in PALETTE], 0)
    pyxel.set_palette([_shaded(_lit(c), _see_through) for c in PALETTE], SHADE)


def set_see_through(pct):
    """0-100 % of the graph's brightness shown behind the face and number."""
    global _see_through
    pct = max(0, min(100, int(pct)))
    if pct != _see_through:
        _see_through = pct
        _apply_palette()


def set_eyes(i):
    # the eye colour: 0 blue, 1 green, 2 brown
    rgb = EYES[i] if 0 <= i < len(EYES) else EYES[0]
    if rgb != PALETTE[EYE]:
        PALETTE[EYE] = rgb
        if _see_through is not None:
            _apply_palette()


def set_sky(cols):
    """The four colours behind the weather, from the top down."""
    if PALETTE[SKY:SKY + SKY_N] != cols:
        for i in range(SKY_N):
            PALETTE[SKY + i] = cols[i]
        _apply_palette()


def set_night_brightness(pct):
    """How bright the display is at night, 0-100 % (0 turns it dark)."""
    global _night_bright
    _night_bright = max(0, min(100, int(pct)))


def set_night(level):
    """0 by day .. 1 at night: dims the whole palette toward the night brightness, in 5 % steps."""
    global _bright
    level = max(0.0, min(1.0, level))
    bright = int(round((100 - (100 - _night_bright) * level) / 5)) * 5
    if bright != _bright:
        _bright = bright
        _apply_palette()


# ---------------------------------------------------------------- animation state
_frame = 0
_newest = None          # timestamp of the newest reading seen
_zone_prev = None       # its zone
_from = None            # column values when the current slide began (None = from the bottom)
_to = None              # column values now
_slide_at = -SLIDE_F    # frame the current slide began
_view_at = 0            # frame the graph/number/TIR cycle began
_eye_y = 1.0            # eye row, gliding toward the trend row
_blink_at = 40
_glance_at = 120
_glance_dir = 0
_glance_until = 0
_wink_until = 0
_shades_at = -SHADES_F  # frame the sunglasses went on
_hum = False            # in range for HUM_MIN at the newest value
_friend = False         # the critter's friend comes along (the day after a good day)
_night_clock = True     # at night show a clock instead of the graph (a setting)
_yawn_at = 0
_night = 0.0
_wake_at = -WAKE_F
_who = None             # (index, letter) of the person shown, with two people
_weather = None         # an object with draw(frame) while there is fresh weather, else None
_drink = None           # an object with draw(frame) while there is a warm drink, else None
_light = None           # a sun.Light while the length of the day is switched on, else None
_motion = None          # a motion.Motion while the mug has a motion sensor
_tapped = None          # the view the latest tap showed
_slots = {}             # person index -> (_newest, _zone_prev, _hum) while the other is shown
_steep = None           # a steep.Steep while the tea timer runs, else None
_ny = None              # newyear.py once it has been needed; False after it failed
_seed = 12345


def _rand(n):
    """0..n-1 from a small LCG; MicroPython ports differ in what `random` offers."""
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return (_seed >> 16) % n


def reset():
    global _frame, _newest, _zone_prev, _from, _to, _slide_at, _view_at, _eye_y
    global _blink_at, _glance_at, _glance_dir, _glance_until, _wink_until
    global _shades_at, _hum, _yawn_at, _night, _wake_at, _who, _tapped
    _tapped = None
    _frame, _newest, _zone_prev, _from, _to, _who = 0, None, None, None, None, None
    _slots.clear()
    _slide_at, _view_at, _eye_y = -SLIDE_F, 0, 1.0
    _blink_at, _glance_at, _glance_dir, _glance_until, _wink_until = 40, 120, 0, 0, 0
    _shades_at, _hum = -SHADES_F, False
    _yawn_at, _night, _wake_at = 0, 0.0, -WAKE_F
    critter.reset()
    extras.reset()
    look.reset()
    if _ny:
        _ny.reset()


def set_night_clock(on):
    """At night, a dimmed clock with the glucose value under it replaces the graph."""
    global _night_clock
    _night_clock = bool(on)


def set_motion(m):
    global _motion
    _motion = m


def set_weather(w):
    """The weather view joins the cycle while w (weather.Weather with fresh data) is not None."""
    global _weather
    _weather = w


def set_drink(d):
    """The drink view joins the cycle while d (drink.Drink with a warm drink) is not None."""
    global _drink
    _drink = d


def set_light(s):
    """The time in range also shows the length of the day while s (sun.Light) is not None."""
    global _light
    _light = s


def _newyear(when, need=False):
    """newyear.py, imported the first time it has something to do: in the last minute of the
    year, the first 20 minutes of the new one, or for the try-out (need). It is not loaded at
    start-up, to leave memory for the rest. None if it is not wanted yet or does not fit."""
    global _ny
    if _ny is False:
        return None                                    # it failed once: no show until a restart
    if _ny is None:
        if not need and (when is None or not (clock.eve(when[0], when[1])
                                              or clock.new_year(when[0], when[1]))):
            return None
        try:
            import gc
            gc.collect()
            import newyear
            _ny = newyear
        except Exception as e:                         # no memory to compile it, or a fault
            _ny_failed(e)
            return None
    return _ny


def _ny_failed(e):
    """A fault in the New Year show must never stop the glucose graph: leave the show out."""
    global _ny
    print("new year off:", repr(e)[:60])
    _ny = False


def set_count(left):
    """Seconds left of the year during its last ten seconds (10 .. 1), else None."""
    m = _newyear(None, bool(left))
    if m is not None:
        m.left = left


def demo(year):
    """Try out the New Year show now (newyear.py)."""
    m = _newyear(None, True)
    if m is not None:
        m.demo(_frame, year)


def party(when, own=False):
    """The countdown or the new year filling the display, when it is time (or tried out): draws
    them and returns True. own: called instead of draw() (no values yet), so it counts the frame."""
    global _frame
    if own:
        _frame += 1
    m = _newyear(when)
    if m is None:
        return False
    try:
        return m.party(_frame, when)
    except Exception as e:
        _ny_failed(e)
        return False


def set_steep(s):
    """The tea timer's ring around the display while s (steep.Steep) runs."""
    global _steep
    _steep = s


def set_friend(on):
    """The critter's friend comes along on its walks (main decides: yesterday was a good day)."""
    global _friend
    _friend = bool(on)


def setup():
    global _see_through, _bright
    _see_through, _bright = SEE_THROUGH, 100
    _apply_palette()
    reset()


def _veil(x, y, w, h):
    """Dim what is already drawn in the box to the see-through level, so the bars stay visible."""
    for yy in range(max(0, y), min(H, y + h)):
        for xx in range(max(GRAPH_X, x), min(W, x + w)):
            c = pyxel.pget(xx, yy)
            if c != BG and c < SHADE:
                pyxel.pset(xx, yy, SHADE + c)


def _zone(v, low, high):
    return "low" if v < low else ("inrange" if v <= high else "high")


def _full(z):
    return 2 if z == "low" else (6 if z == "high" else 4)


def _height(v):
    """How far up the display a value reaches, 0.0 (the bottom row) .. 15.0 (the top one)."""
    t = (v - Y_LO) / (Y_HI - Y_LO)
    return (0.0 if t < 0 else (1.0 if t > 1 else t)) * (H - 1) + 0.0001


def _row(v):
    """The highest row a value fills; what is left over glows in the row above (_bars)."""
    return H - 1 - int(_height(v))


def _columns(values, cols):
    """Average the series into `cols` columns (None where there is nothing)."""
    out = [None] * cols
    n = len(values)
    if n == 0:
        return out
    per = n / cols
    for c in range(cols):
        a = int(c * per)
        b = max(a + 1, int((c + 1) * per))
        chunk = values[min(a, n):min(b, n)]
        out[c] = sum(chunk) / len(chunk) if chunk else values[-1]
    return out


# 5 wide x 6 high. Eyes on row 0, 1 or 2 (rising, flat, falling); mouth on rows 4-5.
MOUTHS = {
    "smile": ("1...1", ".111."),
    "flat": (".....", "11111"),
    "frown": (".111.", "1...1"),
    "oh": (".111.", ".111."),
}
FACE_W = 5


def trend(readings):
    """+1 rising, -1 falling, 0 flat or unknown, from the newest reading and one 10+ min older."""
    if len(readings) < 2:
        return 0
    t1, v1 = readings[-1]
    for t0, v0 in reversed(readings[:-1]):
        minutes = (t1 - t0) / 60000
        if minutes >= TREND_MIN:
            if minutes > 30:
                return 0          # a gap in the data says nothing about the trend
            rate = (v1 - v0) / minutes
            return 1 if rate > TREND_RATE else (-1 if rate < -TREND_RATE else 0)
    return 0


def _eyes_state(stale, greet=False):
    """open | blink | sleep | wink | greet | shades | yawn | wake, and the sideways glance."""
    global _blink_at, _glance_at, _glance_dir, _glance_until, _yawn_at
    if stale:
        return "sleep", 0
    if _frame < _wink_until:
        return "wink", 0
    if greet:
        return "greet", 0                           # winks back at the waving critter
    if _frame < _wake_at + WAKE_F:
        return "wake", 0
    if _frame < _shades_at + SHADES_F and _night < 0.5:
        return "shades", 0
    slow = 2 if _night >= 0.5 else 1                 # at night everything takes twice as long
    if _night >= 1.0:
        if _frame >= _yawn_at + YAWN_F:
            _yawn_at = _frame + 600 + _rand(600)     # a yawn every 1-2 min
        if _yawn_at <= _frame:
            return "yawn", 0
    if _frame >= _blink_at + 2 * slow:
        _blink_at = _frame + (30 + _rand(50)) * slow  # every 3-8 s (6-16 s at night)
    if _frame >= _glance_at:
        _glance_dir = 1 if _rand(2) else -1
        _glance_until = _frame + 8 + _rand(8)
        _glance_at = _frame + 80 + _rand(120)        # every 8-20 s
    glance = _glance_dir if _frame < _glance_until and slow == 1 else 0
    if _blink_at <= _frame < _blink_at + 2 * slow:
        return "blink", glance
    return "open", glance


def _face(x, mood, direction, col, eyes, glance):
    # col: grey turns the whole face grey
    global _eye_y
    target = 1 - direction
    _eye_y += max(-0.25, min(0.25, target - _eye_y))   # glide a row in 4 frames
    row = int(_eye_y + 0.5)
    mouth = MOUTHS[mood]
    skin, eye = (GRAY, GRAY) if col == GRAY else (SKIN, EYE)
    if eyes in ("sleep", "yawn") or (eyes == "wake" and _frame < _wake_at + WAKE_F // 2):
        for dx in (0, 1, 3, 4):
            pyxel.pset(x + dx, 2, skin)                 # closed eyelids
        if eyes != "sleep":
            mouth = YAWN
    elif eyes == "shades":
        drop = max(0, 3 - (_frame - _shades_at))     # they slide down into place
        _glyph(x, 1 - drop, SHADES, SHADES_COL)        # brown, darker than brown eyes
    elif eyes in ("wink", "greet"):
        pyxel.pset(x + 1, row, eye)
        pyxel.pset(x + 3, row, skin)                    # the winking eye is shut
        pyxel.pset(x + 4, row, skin)
    elif eyes in ("open", "wake"):
        pyxel.pset(x + 1 + glance, row, eye)
        pyxel.pset(x + 3 + glance, row, eye)
    for r, line in enumerate(mouth):
        for c in range(FACE_W):
            if line[c] == "1":
                pyxel.pset(x + c, 4 + r, skin)


def _glyph(x, y, rows, col, sx=1, sy=1):
    for r in range(len(rows)):
        line = rows[r]
        for c in range(len(line)):
            if line[c] == "1":
                for yy in range(sy):
                    for xx in range(sx):
                        pyxel.pset(x + c * sx + xx, y + r * sy + yy, col)


def _text_width(s, sx=1):
    w = 0
    for ch in s:
        g = FONT.get(ch)
        w += (len(g[0]) if g else 3) * sx + 1
    return w - 1 if s else 0


def _text(x, y, s, col, sx=1, sy=1):
    if sx == 2 and sy == 2:
        for ch in s:                                  # large: digits of their own, with round corners
            g = look.BIG[ch]
            _glyph(x, y, g, col)
            x += len(g[0]) + 1
        return
    for ch in s:
        g = FONT.get(ch)
        if g is None:
            x += 3 * sx + 1
            continue
        _glyph(x, y, g, col, sx, sy)
        x += len(g[0]) * sx + 1


def fmt(mgdl, unit):
    if unit == "mgdl":
        return str(int(round(mgdl)))
    return "%.1f" % (mgdl / MGDL_PER_MMOL)


def countdown(progress, backup=False):
    """Column 0: a faint bar with a light tip, empty right after a fetch and full just before the
    next one (progress 0..1); amber while a backup source is used. None, while polling is paused,
    leaves the column empty."""
    if progress is None:
        return
    n = min(H, int(max(0.0, progress) * (H + 1)))
    for i in range(n - 1):
        pyxel.pset(0, H - 1 - i, TRACK_AMBER if backup else TRACK)
    if n:
        pyxel.pset(0, H - n, AMBER if backup else LIGHT)


# ---------------------------------------------------------------- frame logic
def _shown():
    """The column values on screen this frame, part-way through a slide."""
    if _to is None:
        return []
    t = min(1.0, (_frame - _slide_at) / SLIDE_F)
    e = 1 - (1 - t) * (1 - t)                         # ease out
    out = []
    for c in range(len(_to)):
        b = _to[c]
        if b is None:
            out.append(None)
            continue
        a = _from[c] if _from is not None and _from[c] is not None else Y_LO
        out.append(a + (b - a) * e)
    return out


def in_range_minutes(readings, low, high):
    """How long glucose has stayed in range up to the newest reading, in minutes; gaps of more
    than 15 minutes end the stretch."""
    if not readings or not (low <= readings[-1][1] <= high):
        return 0
    newest = start = readings[-1][0]
    for t, v in reversed(readings[:-1]):
        if not (low <= v <= high) or start - t > 15 * 60000:
            break
        start = t
    return (newest - start) / 60000


def _track(readings, stale, low, high):
    """Notice a new reading: start the slide, and the wink when it brings glucose into range."""
    global _newest, _zone_prev, _from, _to, _slide_at, _view_at, _wink_until, _shades_at, _hum
    cols = _columns([v for _, v in readings], DATA_W)
    newest = readings[-1][0] if readings else None
    if newest != _newest:
        if _newest is None:
            _from = None                                # first graph: every bar grows
        else:
            _from = _shown()
            if _from:
                _from[-1] = None                        # the newest bar grows from the bottom
        _slide_at = _frame
        _view_at = _frame                               # show the graph while it moves
        if readings:
            z = _zone(readings[-1][1], low, high)
            minutes = in_range_minutes(readings, low, high)
            _hum = not stale and minutes >= HUM_MIN
            if _zone_prev not in (None, "inrange") and z == "inrange" and not stale:
                _wink_until = _frame + WINK_F
            elif not stale and minutes >= SHADES_MIN:
                _shades_at = _frame
            _zone_prev = z
        _newest = newest
    _to = cols


def _switch(who):
    """Another person on the display: keep each one's newest value, zone and humming apart, so a
    switch neither winks nor restarts the views, and slide the curve over to the new one."""
    global _who, _newest, _zone_prev, _hum, _from, _slide_at
    key = None if who is None else who[0]
    if key == (None if _who is None else _who[0]):
        _who = who
        return
    if _who is not None:
        _slots[_who[0]] = (_newest, _zone_prev, _hum)
    _newest, _zone_prev, _hum = _slots.get(key, (None, None, False))
    if _newest is not None:
        _from = _shown()
        _slide_at = _frame
    _who = who


def _shows():
    shows = ["big"]
    if _drink is not None:
        shows.append("drink")
    if _weather is not None:
        shows.append("weather")
    shows.append("tir")
    return shows


def view():
    """graph | big | drink | weather | tir, cycling: graph 30 s, then the large number for 4 s,
    graph 30 s, the drink for 4 s (while there is a warm drink), graph 30 s, the weather for 4 s
    (when there is weather), graph 30 s, the time in range for 4 s (6 s with the
    length of the day)."""
    round_ = GRAPH_F + VIEW_F
    shows = _shows()
    pos = _pos(shows)
    if pos >= len(shows) * round_:
        return shows[-1]                                # the time in range, a little longer
    if pos % round_ < GRAPH_F:
        return "graph"
    return shows[pos // round_]


def _pos(shows):
    """How many frames into the whole cycle we are."""
    extra = LIGHT_F if _light is not None else 0
    return (_frame - _view_at) % (len(shows) * (GRAPH_F + VIEW_F) + extra)


def skip():
    """A tap shows the drink, the weather and the time in range by turns (those there are; only
    the time in range without the others); the cycle then goes on from there."""
    global _tapped
    taps = _shows()[1:]
    v = view()
    if v in taps:
        want = taps[(taps.index(v) + 1) % len(taps)]
    elif _tapped in taps:
        want = taps[(taps.index(_tapped) + 1) % len(taps)]
    else:
        want = taps[0]
    _tapped = want
    show(want)


def show(want):
    """Jump the cycle to the view want (one of _shows()) now; it then goes on from there."""
    global _view_at
    shows = _shows()
    if want in shows:
        _view_at = _frame - shows.index(want) * (GRAPH_F + VIEW_F) - GRAPH_F


def _breathe(z, stale):
    if stale:
        return
    period = BREATH_F * (2 if _night >= 0.5 else 1)
    k = 0.6 + 0.4 * (0.5 + 0.5 * math.cos(2 * math.pi * _frame / period))
    rgb = _lit(_mix(BASE[BG], BASE[_full(z)], k))
    pyxel.set_palette([rgb], PULSE)
    pyxel.set_palette([_shaded(rgb, _see_through)], SHADE + PULSE)


def _bars(cols, stale, low, high, edge=True):
    """The curve. edge: also the pixel above each bar (not while the tops are sand)."""
    n = len(cols)
    for c in range(n):
        v = cols[c]
        if v is None:
            continue
        x = GRAPH_X + c
        top = _row(v)
        z = _zone(v, low, high)
        zi = ZONES.index(z)
        base = GRAD + zi * GRAD_STEPS
        up = _height(v)
        k = int((up - int(up)) * (len(EDGES) + 1))
        if edge and k and not (stale and c == n - 1):
            pyxel.pset(x, top - 1, EDGE + zi * len(EDGES) + k - 1)
        span = H - 1 - top
        for y in range(top + 1, H):
            k = (H - 1 - y) * GRAD_STEPS // span      # 0 at the bottom, brighter upward
            pyxel.pset(x, y, base + min(k, GRAD_STEPS - 1))
        if c == n - 1:
            _breathe(z, stale)
            pyxel.pset(x, top, GRAY if stale else PULSE)
        else:
            pyxel.pset(x, top, _full(z))


def _now(readings, stale, low, high, unit):
    """Text, text colour, face colour, mood and trend for the newest value."""
    cur = readings[-1][1] if readings else None
    txt = "--" if cur is None else fmt(cur, unit)
    if stale or cur is None:
        return txt, GRAY, GRAY, "flat", 0
    z = _zone(cur, low, high)
    col = 2 if z == "low" else (6 if z == "high" else WHITE)
    mood = "frown" if z == "low" else ("flat" if z == "high" else "smile")
    return txt, col, _full(z), mood, trend(readings)


def _draw_graph(readings, stale, low, high, unit, when):
    cols = _shown()
    sand = _motion is not None and _motion.pouring()
    _bars(cols, stale, low, high, not sand)
    txt, col, face_col, mood, direction = _now(readings, stale, low, high, unit)
    width = FACE_W + 2 + _text_width(txt)
    x = GRAPH_X + (W - GRAPH_X - width) // 2
    if sand:
        _motion.pour(cols)
        walk, greet = (), False
    else:
        if _frame >= _slide_at + SLIDE_F:
            forecast.draw(readings, stale, low, high)
        tops = [None if v is None else _row(v) for v in cols]
        if extras.snowing(when):
            extras.snow(_frame, tops, GRAPH_X)
        quiet = stale or _night > 0 or _frame < _slide_at + SLIDE_F
        walk, greet = critter.step(_frame, tops, x - GRAPH_X, quiet, _friend)
    eyes, glance = _eyes_state(stale, greet)
    if eyes in ("wink", "greet"):
        mood = "smile"
    if sand and not stale:
        mood, eyes, glance = "oh", "open", 0           # gapes at the sand
    _veil(x - 1, 0, width + 2, 7)   # the graph shows through, dimmed, behind face and number
    extras.dress(x, when)
    _face(x, mood, direction, face_col, eyes, glance)
    _text(x + FACE_W + 2, 1, txt, col)
    if eyes == "sleep":
        # a small "z" drifts up beside the face, one row every 4 frames
        zx = max(GRAPH_X, x - 5)
        zy = 6 - (_frame % 32) // 4
        _veil(zx, zy, 3, 3)
        _glyph(zx, zy, ZZZ, GRAY)
    elif eyes == "wake" and _frame >= _wake_at + WAKE_F // 2 and _frame % 4 < 2:
        for sx, sy in ((x - 2, 0), (x - 2, 3), (x - 3, 6), (x + width + 1, 0)):
            pyxel.pset(sx, sy, AMBER)                   # a few rays of morning sun
    elif eyes == "wink" and _frame % 2 == 0:
        for _ in range(3):
            sx = x - 2 + _rand(width + 4)
            sy = _rand(8)
            if pyxel.pget(sx, sy) in (BG,) or pyxel.pget(sx, sy) >= SHADE:
                pyxel.pset(sx, sy, WHITE if _rand(2) else AMBER)
    extras.notes(_frame, x, _hum and not stale and _night < 0.5)
    for cx, cy, glyph, kind in walk:                    # in front, so it climbs over the face
        _glyph(GRAPH_X + cx, cy, glyph, KINDS[kind])
    views.letter(_who, 0)


def draw(readings, stale, low, high, unit, progress=None, night=0.0, when=None, who=None,
         other=None, backup=False):
    """readings: [(epoch_ms, mg_dl)] oldest first. stale: the newest reading is older than
    STALE_MIN minutes, or its age is unknown; the face, number and newest bar then turn grey.
    progress: how far the wait for the next Dexcom fetch has come, 0..1, or None.
    night: 0 by day .. 1 at night (night mode), see clock.night_level.
    when: (local day, minutes since local midnight) from clock.local_day, or None without a
    synced clock; it brings the snow, hat, flowers and fireworks.
    who: (index, letter) of the person shown when the mug follows two, else None; other: the
    other person's (readings, stale) for the night clock, or None. backup: the values come from
    the backup source (the countdown bar turns amber).
    Call once per frame; draws into the frame and the main loop puts it on the screen."""
    global _frame, _night, _wake_at
    _frame += 1
    ny = _newyear(when)
    if ny is not None and ny.trying(_frame):
        night = 0.0                                     # the try-out is always bright
    if _night >= 0.5 > night:
        _wake_at = _frame                               # good morning
    _night = night
    set_night(night)
    _switch(who)
    _track(readings, stale, low, high)
    _moved()
    v = view() if readings else "graph"
    if _night_clock and when is not None and _night >= 0.5:
        v = "night"
    elif _motion is not None and _motion.pouring():
        v = "graph"                                     # the sand pours out of the graph
        look.reset()                                    # at once, without a slide
    look.turn(_frame, v)
    pyxel.cls(BG)
    if party(when):
        look.reset()
        return
    countdown(progress, backup)
    if v == "night":
        pair = [(readings, stale)]
        if other is not None and who is not None:
            pair = [(readings, stale), other] if who[0] == 0 else [other, (readings, stale)]
        views.night_clock(pair, low, high, unit, when)
    elif v == "big":
        views.big(readings, stale, low, high, unit, when)
        if when is not None:
            views.letter(_who, 11)
    elif v == "weather":
        _weather.draw(_frame, None if when is None else views.hhmm(when))
    elif v == "drink":
        _drink.draw(_frame, _steep.left() if _steep is not None and _steep.running()
                    else None if when is None else views.hhmm(when))
    elif v == "tir":
        row = None
        if _light is not None and when is not None:
            shows = _shows()
            _light.set_day(when[0])
            row = _light.row(_pos(shows) - len(shows) * (GRAPH_F + VIEW_F) + VIEW_F)
        views.tir(readings, low, high, _who is not None, when, _who, row)
        if when is None:
            views.letter(_who, 0)
    else:
        _draw_graph(readings, stale, low, high, unit, when)
    look.slide(_frame)
    if _steep is not None:
        _steep.draw(_frame)
    if ny is not None and ny.rockets(_frame, when):
        try:
            ny.fireworks(_frame)
        except Exception as e:
            _ny_failed(e)


def _moved():
    """Taps and the end of the sand, from the motion sensor."""
    global _from, _slide_at, _view_at
    if _motion is None:
        return
    _motion.poll(_frame)
    if _motion.over():
        _from, _slide_at, _view_at = None, _frame, _frame   # the bars grow back from the bottom
    for _ in range(_motion.take_taps()):
        skip()


def message(text, col=AMBER):
    """A short status word in the built-in font (SETUP, LOGIN, ERROR ...)."""
    look.reset()
    pyxel.cls(BG)
    pyxel.text(max(0, (W - len(text) * 4) // 2), 5, text, col)


def ble_dot():
    """Top-left pixel in blue while a phone is connected over Bluetooth."""
    pyxel.pset(0, 0, BLUE)
