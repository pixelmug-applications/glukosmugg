# splash.py — the pictures while there is no value yet. At the start a curve is drawn across the
# display, draws together and becomes GlukosMugg's sign, a small mug with the curve in it, which
# then sways gently until the first value comes. When the mug needs something, a calm picture with
# a short word: a phone (SETUP), a padlock (LOGIN?) or a cloud (ERROR).
# Loaded only while it is needed: graph.py drops it from memory when the first value is here.

import math

import micropyxel as pyxel

import look
import theme

W, H = 32, 16
DRAW_F = 14               # the curve is drawn in 1.4 s ...
MORPH_F = 10              # ... draws together in 1 s ...
MUG_F = 6                 # ... and the mug appears around it
MUG_X, MUG_Y = 8, 2       # 16 x 12, its inside in columns 9-18 down to row 12
MUG = (16, "1..........1...."
           "1..........1...."
           "1..........111a."
           "1..........1..1."
           "1..........1..1."
           "1..........1..1."
           "1..........1..1."
           "1..........111a."
           "1..........1...."
           "1..........1...."
           "1..........1...."
           "a1111111111a....")

ICONS = {   # l light grey, c the word's colour, d dark
    "SETUP": ("lllll....", "l...l.c..", "l...l..c.", "l...l.c.c", "l...l..c.", "l...l.c..", "l.d.l....", "lllll...."),
    "LOGIN?": ("..lll..", ".l...l.", ".l...l.", "ccccccc", "ccc.ccc", "ccc.ccc", "ccccccc"),
    "ERROR": ("....lll....", "..lllllll..", ".lllllllll.", "lllllllllll", ".lllllllll.", "...........", "...c.c.c..."),
}

_f = 0


def restart():
    global _f
    _f = 0


def _wave(x0, x1, base, high, sway, turns, phase, upto, head):
    """A filled curve in emerald between columns x0 and x1 (floats), standing on row base.
    sway: how much of its height the waves take."""
    a, b = int(x0 + 0.5), int(x1 + 0.5)
    for x in range(a, min(b, upto) + 1):
        u = (x - x0) / (x1 - x0)
        v = high * (1 - sway + sway * math.sin(2 * math.pi * turns * u + phase))
        n = int(v)
        k = int((v - n) * (len(theme.EDGES) + 1))
        for i in range(n):
            pyxel.pset(x, base - i, theme.GRAD + theme.GRAD_STEPS + min(theme.GRAD_STEPS - 1,
                                                                       i * theme.GRAD_STEPS // max(1, n)))
        pyxel.pset(x, base - n, theme.WHITE if head and x == upto else theme.TOPS[1])
        if k:
            pyxel.pset(x, base - n - 1, theme.EDGE + len(theme.EDGES) + k - 1)


def _start():
    f = _f
    if f < DRAW_F:
        t = (f + 1) / DRAW_F
        _wave(1, 30, 14, 9.0, 0.38, 1.4, -1.2, 1 + int(29 * t), f < DRAW_F - 1)
        return
    t = min(1.0, (f - DRAW_F + 1) / MORPH_F)
    e = t * t * (3 - 2 * t)
    if f >= DRAW_F + MORPH_F:                            # the mug appears, brighter step by step
        k = (f - DRAW_F - MORPH_F) * 3 // MUG_F
        col = theme.LIGHT
        if k < 2:
            col = theme.DIM if k == 0 else theme.GRAY
        look._ink(MUG_X, MUG_Y, MUG, col)
    _wave(1 + 8 * e, 30 - 12 * e, int(14 - 2 * e + 0.5), 9.0 - 2.4 * e, 0.38 - 0.16 * e, 1.4 - 0.4 * e,
          -1.2 - max(0, f - DRAW_F - MORPH_F) * 0.09, W, False)


def draw(word, col):
    """One frame. WAIT and LOGIN (the first answer is on its way) are the start picture without a word."""
    global _f
    icon = ICONS.get(word)
    if icon is None:
        _start()
        _f += 1
        return
    look.tones((W - len(icon[0]) + 1) // 2, 1, icon, {"l": theme.LIGHT, "c": col, "d": theme.GRAY})
    pyxel.text(max(0, (W - len(word) * 4 + 1) // 2), 10, word, theme.LIGHT)
