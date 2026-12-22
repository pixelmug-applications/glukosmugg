# look.py — how things look on top of graph.py's drawing: the digits with their smooth corners, the
# value rolling over like an odometer, the slide from one view to the next, and shaded pictures.
# Kept apart from graph.py so each module compiles in less memory on the mug.

import micropyxel as pyxel

import theme

W, H = 32, 16

# The small digits, 3 x 5: the time of day and other text under a view.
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

# Digits with smooth edges: (width, the rows one after another). 1 is lit, a half lit, b faint.
# MID, 7 rows: the value over the graph.
MID = {
    "0": (4, "a11a" "1..1" "1..1" "1..1" "1..1" "1..1" "a11a"),
    "1": (2, "a1" "11" ".1" ".1" ".1" ".1" ".1"),
    "2": (4, "a11a" "1..1" "...1" "..1b" ".1b." "1b.." "1111"),
    "3": (4, "a11a" "1..1" "...1" ".11a" "...1" "1..1" "a11a"),
    "4": (4, "..b1" "..11" ".1b1" "1b.1" "1111" "...1" "...1"),
    "5": (4, "1111" "1..." "111a" "...1" "...1" "1..1" "a11a"),
    "6": (4, "a11a" "1..." "1..." "111a" "1..1" "1..1" "a11a"),
    "7": (4, "1111" "...1" "...1" "..1b" "..1." ".b1." ".1.."),
    "8": (4, "a11a" "1..1" "1..1" "a11a" "1..1" "1..1" "a11a"),
    "9": (4, "a11a" "1..1" "1..1" "a111" "...1" "...1" "a11a"),
    ".": (1, "......1"),
    "-": (3, "..." "..." "..." "111" "..." "..." "..."),
}
# BIG, 8 rows with double uprights: the value alone, the share in range, temperatures, the night clock.
BIG = {
    "0": (6, "a1111a" "11..11" "11..11" "11..11" "11..11" "11..11" "11..11" "a1111a"),
    "1": (4, ".a11" "1111" "..11" "..11" "..11" "..11" "..11" "..11"),
    "2": (6, "a1111a" "11..11" "....11" "...11a" "..11a." ".11a.." "11...." "111111"),
    "3": (6, "a1111a" "11..11" "....11" "..111a" "....11" "....11" "11..11" "a1111a"),
    "4": (6, "...111" "..1111" ".11.11" "11..11" "111111" "....11" "....11" "....11"),
    "5": (6, "111111" "11...." "11...." "11111a" "....11" "....11" "11..11" "a1111a"),
    "6": (6, "a1111a" "11...." "11...." "11111a" "11..11" "11..11" "11..11" "a1111a"),
    "7": (6, "111111" "....11" "....11" "...a11" "...11a" "..a11." "..11a." "..11.."),
    "8": (6, "a1111a" "11..11" "11..11" "a1111a" "11..11" "11..11" "11..11" "a1111a"),
    "9": (6, "a1111a" "11..11" "11..11" "11..11" "a11111" "....11" "....11" "a1111a"),
    ".": (2, "............" "1111"),
    ":": (2, ".." "1111" "...." "1111" ".."),
    "-": (4, "............" "11111111" "............"),
    "%": (6, "11..a1" "11..1a" "...a1." "...1a." "..a1.." "..1a.." ".a1.11" ".1a.11"),
}


def width(s, font):
    return sum(font[ch][0] + 1 for ch in s) - 1


def _ink(x, y, glyph, col, top=0, bottom=H):
    """One digit, only its rows between top and bottom - 1. col: one of theme.BASE, which have soft edges."""
    w, bits = glyph
    soft = theme.AA + 2 * col
    i = 0
    for yy in range(y, y + len(bits) // w):
        if top <= yy < bottom:
            for xx in range(x, x + w):
                b = bits[i]
                i += 1
                if b == "1":
                    pyxel.pset(xx, yy, col)
                elif b != ".":
                    pyxel.pset(xx, yy, soft + (1 if b == "a" else 0))
        else:
            i += w


def text(x, y, s, col, font=BIG):
    for ch in s:
        _ink(x, y, font[ch], col)
        x += font[ch][0] + 1


def tones(x, y, rows, cols):
    """A picture in several colours: cols maps each letter in rows to a colour."""
    for r in range(len(rows)):
        line = rows[r]
        for c in range(len(line)):
            col = cols.get(line[c])
            if col is not None:
                pyxel.pset(x + c, y + r, col)


# ---------------------------------------------------------------- the value, rolling over
ROLL_F = 9                # the digits that changed roll over in 0.9 s
_now = None               # (whose, text, value) on the display
_was = None               # the text that rolls away
_roll_at = -ROLL_F
_up = True


def clear():
    global _now, _was, _roll_at
    _now, _was, _roll_at = None, None, -ROLL_F


def value(frame, x, y, s, v, col, who=None):
    """The value over the graph. When it changes, only the digits that differ roll: upward for a
    higher value, downward for a lower one. who: whose value it is; another person's just appears."""
    global _now, _was, _roll_at, _up
    if _now is None or _now[0] != who or "-" in s + _now[1]:
        _was = None
    elif _now[1] != s:
        _was, _roll_at, _up = _now[1], frame, v >= _now[2]
    _now = (who, s, v)
    t = (frame - _roll_at + 1) / (ROLL_F + 1)
    if _was is None or not 0 <= t < 1:
        _was = None
        text(x, y, s, col, MID)
        return
    d = int(8 * t * t * (3 - 2 * t) + 0.5)               # rows it has rolled, gently in and out
    if not _up:
        d = -d
    x += width(s, MID)
    for k in range(1, max(len(s), len(_was)) + 1):       # from the right, so the decimals line up
        new = MID[s[-k]] if k <= len(s) else None
        old = MID[_was[-k]] if k <= len(_was) else None
        w = (new or old)[0]
        x -= w
        if new is old:
            _ink(x, y, new, col)
        else:
            if old:
                _ink(x + w - old[0], y - d, old, col, y, y + 7)
            if new:
                _ink(x, y - d + (8 if _up else -8), new, col, y, y + 7)
        x -= 1


# ---------------------------------------------------------------- from one view to the next
TURN_F = 5                # the new view slides in from the right over half a second
_old = None               # the picture that slides out, a byte per pixel
_view = None              # the view on the display
_turn_at = None           # frame the slide began
def reset():
    global _view, _turn_at
    _view = _turn_at = None


def turn(frame, view):
    """Call before the display is cleared: when the view changes, keep the picture that is there
    now so it can slide out. The first view after a reset just appears."""
    global _old, _view, _turn_at
    if view == _view:
        return
    if _view is not None and TURN_F:
        if _old is None:
            _old = bytearray(W * H)
        i = 0
        for y in range(H):
            for x in range(W):
                _old[i] = pyxel.pget(x, y)
                i += 1
        _turn_at = frame
    _view = view


def slide(frame):
    """Call when the new view is drawn: while a slide is on, move it in from the right and push the
    old picture out to the left. Column 0, the countdown bar, stays where it is."""
    global _turn_at
    if _turn_at is None:
        return
    t = (frame - _turn_at + 1) / (TURN_F + 1)
    if t >= 1:
        _turn_at = None
        return
    n = W - 1
    left = n - int(n * (1 - (1 - t) * (1 - t)) + 0.5)      # columns of the old picture still seen
    for y in range(H):
        row = y * W
        for x in range(n, left, -1):                      # right to left: nothing is read twice
            pyxel.pset(x, y, pyxel.pget(x - left, y))
        for x in range(1, left + 1):
            pyxel.pset(x, y, _old[row + x + n - left])
