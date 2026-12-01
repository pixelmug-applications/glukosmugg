# graph.py — the 32x16 glucose "VU meter", the same picture the Android app sends as a GIF:
# dark background, the target range as a green band, one bar per column (6 h of readings),
# the newest column emphasised, and the current value centred at the top.

import micropyxel as pyxel

W, H = 32, 16
MGDL_PER_MMOL = 18.0182
Y_LO = 3.0 * MGDL_PER_MMOL   # bottom of the scale, 54 mg/dL
Y_HI = 13.0 * MGDL_PER_MMOL  # top of the scale, 234 mg/dL
STALE_MIN = 16

# 0 bg, 1 band, 2 low, 3 lowDim, 4 inrange, 5 inrangeDim, 6 high, 7 highDim, 8 white, 9 gray, 10 amber,
# 11 blue (Bluetooth connected)
PALETTE = [0x0A0A0E, 0x0E2E16, 0xFF3C3C, 0x781818, 0x3CDC5A, 0x186028, 0xFAC828, 0x785C10,
           0xF5F5F5, 0x787878, 0xFF9500, 0x3C8CFF]
BG, BAND, RED, WHITE, GRAY, AMBER, BLUE = 0, 1, 2, 8, 9, 10, 11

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


def setup():
    pyxel.set_palette(PALETTE, 0)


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


def _columns(values):
    """Average the series into W columns (None where there is nothing)."""
    out = [None] * W
    n = len(values)
    if n == 0:
        return out
    per = n / W
    for c in range(W):
        a = int(c * per)
        b = max(a + 1, int((c + 1) * per))
        chunk = values[min(a, n):min(b, n)]
        out[c] = sum(chunk) / len(chunk) if chunk else values[-1]
    return out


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


def draw(readings, now_ms, low, high, unit):
    """readings: [(epoch_ms, mg_dl)] oldest first. now_ms may be None if the clock is unknown.
    Draws into the frame; the main loop (pyxel.run) puts it on the screen."""
    pyxel.cls(BG)
    r_hi, r_lo = _row(high), _row(low)
    pyxel.rect(0, min(r_hi, r_lo), W, abs(r_lo - r_hi) + 1, BAND)

    cols = _columns([v for _, v in readings])
    for c in range(W - 1):
        v = cols[c]
        if v is None:
            continue
        top = _row(v)
        z = _zone(v, low, high)
        if top < H - 1:
            pyxel.line(c, top + 1, c, H - 1, _dim(z))
        pyxel.pset(c, top, _full(z))

    # The newest column is only its top point, not a filled bar: a full-height bright bar at the
    # right edge reads as a sudden drop, the one shape a glucose graph should never fake.
    stale = bool(readings) and now_ms is not None and (now_ms - readings[-1][0]) / 60000 > STALE_MIN
    last = cols[W - 1]
    if last is not None:
        pyxel.pset(W - 1, _row(last), GRAY if stale else _full(_zone(last, low, high)))

    cur = readings[-1][1] if readings else None
    txt = "--" if cur is None else fmt(cur, unit)
    if stale or cur is None:
        col = GRAY if stale else WHITE
    else:
        z = _zone(cur, low, high)
        col = 2 if z == "low" else (6 if z == "high" else WHITE)
    _text((W - _text_width(txt)) // 2, 1, txt, col)


def message(text, col=AMBER):
    """A short status word in the built-in font (SETUP, LOGIN, ERROR ...)."""
    pyxel.cls(BG)
    pyxel.text(max(0, (W - len(text) * 4) // 2), 5, text, col)


def ble_dot():
    """Top-left pixel in blue while a phone is connected over Bluetooth."""
    pyxel.pset(0, 0, BLUE)
