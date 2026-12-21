# look.py — how things look on top of graph.py's drawing: the large digits, the slide from one view
# to the next, and shaded pictures.
# Kept apart from graph.py so each module compiles in less memory on the mug.

import micropyxel as pyxel

W, H = 32, 16

# The large digits, 6 x 10 with round corners, for the value, the share in range, the temperatures
# and the night clock. As wide as graph.FONT drawn at twice its size, so either fits the same room.
_A, _B, _C, _D = ".1111.", "111111", "11..11", "....11"
BIG = {
    "0": (_A, _B, _C, _C, _C, _C, _C, _C, _B, _A),
    "1": ("..11..", ".111..", "1111..", "..11..", "..11..", "..11..", "..11..", "..11..", _B, _B),
    "2": (_A, _B, _C, _D, "...111", "..111.", ".111..", "111...", _B, _B),
    "3": (_A, _B, _C, _D, "..111.", "..111.", _D, _C, _B, _A),
    "4": ("...111", "..1111", ".11.11", _C, _C, _B, _B, _D, _D, _D),
    "5": (_B, _B, "11....", "11111.", _B, _D, _D, _C, _B, _A),
    "6": (_A, _B, "11....", "11....", "11111.", _B, _C, _C, _B, _A),
    "7": (_B, _B, _D, "...11.", "...11.", "..11..", "..11..", "..11..", "..11..", "..11.."),
    "8": (_A, _B, _C, _C, _A, _A, _C, _C, _B, _A),
    "9": (_A, _B, _C, _C, _B, ".11111", _D, _D, _B, _A),
    ".": ("..", "..", "..", "..", "..", "..", "..", "..", "11", "11"),
    ":": ("..", "..", "11", "11", "..", "..", "11", "11", "..", ".."),
    "-": ("......", "......", "......", "......", _B, _B, "......", "......", "......", "......"),
    "%": ("11...1", "11..11", "....11", "...11.", "...11.", "..11..", "..11..", ".11...", _C, "1...11"),
}


def tones(x, y, rows, cols):
    """A picture in several colours: cols maps each letter in rows to a colour."""
    for r in range(len(rows)):
        line = rows[r]
        for c in range(len(line)):
            col = cols.get(line[c])
            if col is not None:
                pyxel.pset(x + c, y + r, col)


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
