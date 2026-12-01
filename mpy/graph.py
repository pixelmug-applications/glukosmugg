# graph.py — the 32x16 glucose "VU meter": dark background, one bar per column (6 h of
# readings in columns 1-31), and at the top a small face plus the current value. Column 0 is a
# light-grey bar that fills from the bottom up until the mug next asks Dexcom for a value. The face's colour and mouth
# show where the value is (green smile in range, yellow straight mouth high, red frown low);
# its eyes look up while glucose rises and down while it falls.

import micropyxel as pyxel

W, H = 32, 16
MGDL_PER_MMOL = 18.0182
Y_LO = 3.0 * MGDL_PER_MMOL   # bottom of the scale, 54 mg/dL
Y_HI = 13.0 * MGDL_PER_MMOL  # top of the scale, 234 mg/dL
STALE_MIN = 16
TREND_MIN = 10          # compare with a reading at least this many minutes older
TREND_RATE = 1.0        # mg/dL per minute; Dexcom calls anything slower "flat"

# 0 bg, 1 band, 2 low, 3 lowDim, 4 inrange, 5 inrangeDim, 6 high, 7 highDim, 8 white, 9 gray, 10 amber,
# 11 blue (Bluetooth connected), 12 light grey (time to the next value)
PALETTE = [0x0A0A0E, 0x0E2E16, 0xFF3C3C, 0x781818, 0x3CDC5A, 0x186028, 0xFAC828, 0x785C10,
           0xF5F5F5, 0x787878, 0xFF9500, 0x3C8CFF, 0xB4B4B4]
BG, BAND, RED, WHITE, GRAY, AMBER, BLUE, LIGHT = 0, 1, 2, 8, 9, 10, 11, 12
GRAPH_X = 1             # the graph's first column; column 0 holds the countdown bar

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
}


# Behind the face and number the graph shows through a dark panel. "See-through" is how much of
# the graph's brightness remains there: 40 % by default, 0 % is a black panel, 100 % no panel.
# The shaded colours are a second copy of the palette, rebuilt when the setting changes.
SEE_THROUGH = 40              # percent, default
SHADE = len(PALETTE)          # colour i behind the panel is index SHADE + i
_see_through = None


def _shaded(rgb, pct):
    r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
    return ((r * pct // 100) << 16) | ((g * pct // 100) << 8) | (b * pct // 100)


def set_see_through(pct):
    """0-100 % of the graph's brightness shown behind the face and number."""
    global _see_through
    pct = max(0, min(100, int(pct)))
    if pct != _see_through:
        _see_through = pct
        pyxel.set_palette([_shaded(c, pct) for c in PALETTE], SHADE)


def setup():
    pyxel.set_palette(PALETTE, 0)
    set_see_through(SEE_THROUGH)


def _veil(x, y, w, h):
    """Dim what is already drawn in the box to the see-through level, so the bars stay visible."""
    for yy in range(max(0, y), min(H, y + h)):
        for xx in range(max(0, x), min(W, x + w)):
            c = pyxel.pget(xx, yy)
            if c != BG and c < SHADE:
                pyxel.pset(xx, yy, SHADE + c)


def _zone(v, low, high):
    return "low" if v < low else ("inrange" if v <= high else "high")


def _full(z):
    return 2 if z == "low" else (6 if z == "high" else 4)


def _dim(z):
    return 3 if z == "low" else (7 if z == "high" else 5)


def _row(v):
    t = (v - Y_LO) / (Y_HI - Y_LO)
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return int(round((1 - t) * (H - 1)))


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


def _face(x, mood, direction, col):
    eye_row = 1 - direction
    pyxel.pset(x + 1, eye_row, col)
    pyxel.pset(x + 3, eye_row, col)
    for r, row in enumerate(MOUTHS[mood]):
        for c in range(FACE_W):
            if row[c] == "1":
                pyxel.pset(x + c, 4 + r, col)


def _text_width(s):
    w = 0
    for ch in s:
        g = FONT.get(ch)
        w += (len(g[0]) if g else 3) + 1
    return w - 1 if s else 0


def _text(x, y, s, col):
    for ch in s:
        g = FONT.get(ch)
        if g is None:
            x += 4
            continue
        for r in range(len(g)):
            row = g[r]
            for c in range(len(row)):
                if row[c] == "1":
                    pyxel.pset(x + c, y + r, col)
        x += len(g[0]) + 1


def fmt(mgdl, unit):
    if unit == "mgdl":
        return str(int(round(mgdl)))
    return "%.1f" % (mgdl / MGDL_PER_MMOL)


def countdown(progress):
    """Column 0: light grey from the bottom up, empty right after a fetch and full just before
    the next one (progress 0..1). None, while polling is paused, leaves the column empty."""
    if progress is None:
        return
    n = min(H, int(max(0.0, progress) * (H + 1)))
    for i in range(n):
        pyxel.pset(0, H - 1 - i, LIGHT)


def draw(readings, stale, low, high, unit, progress=None):
    """readings: [(epoch_ms, mg_dl)] oldest first. stale: the newest reading is older than
    STALE_MIN minutes, or its age is unknown; the face, number and newest bar then turn grey.
    progress: how far the wait for the next Dexcom fetch has come, 0..1, or None.
    Draws into the frame; the main loop (pyxel.run) puts it on the screen."""
    pyxel.cls(BG)
    countdown(progress)

    # Every column, the newest included, is a dim bar with a bright top point. The newest is not
    # drawn brighter: a full-height bright bar at the right edge reads as a sudden drop, and an
    # unfilled one looks broken. Only its top point turns grey when the data is stale.
    n = W - GRAPH_X
    cols = _columns([v for _, v in readings], n)
    for c in range(n):
        v = cols[c]
        if v is None:
            continue
        x = GRAPH_X + c
        top = _row(v)
        z = _zone(v, low, high)
        if top < H - 1:
            pyxel.line(x, top + 1, x, H - 1, _dim(z))
        pyxel.pset(x, top, GRAY if (stale and c == n - 1) else _full(z))

    cur = readings[-1][1] if readings else None
    txt = "--" if cur is None else fmt(cur, unit)
    if stale or cur is None:
        col = face_col = GRAY
        mood, direction = "flat", 0
    else:
        z = _zone(cur, low, high)
        col = 2 if z == "low" else (6 if z == "high" else WHITE)
        face_col = _full(z)
        mood = "frown" if z == "low" else ("flat" if z == "high" else "smile")
        direction = trend(readings)
    width = FACE_W + 2 + _text_width(txt)
    x = GRAPH_X + (W - GRAPH_X - width) // 2
    _veil(x - 1, 0, width + 2, 7)   # the graph shows through, dimmed, behind face and number
    _face(x, mood, direction, face_col)
    _text(x + FACE_W + 2, 1, txt, col)


def message(text, col=AMBER):
    """A short status word in the built-in font (SETUP, LOGIN, ERROR ...)."""
    pyxel.cls(BG)
    pyxel.text(max(0, (W - len(text) * 4) // 2), 5, text, col)


def ble_dot():
    """Top-left pixel in blue while a phone is connected over Bluetooth."""
    pyxel.pset(0, 0, BLUE)
