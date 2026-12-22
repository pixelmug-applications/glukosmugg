# views.py — the screens that take the graph's place for a moment: the large number with its
# trend arrow (and the time of day under it), the time in range (with the time of day), and the
# night clock; plus the
# person's letter drawn over the graph.
# Kept apart from graph.py so each module compiles in less memory on the mug; it draws with
# graph.py's font and colours, imported when first drawn (graph.py imports this module).


def hhmm(when):
    """'14:35' for when = (local day, minutes since local midnight)."""
    return "%02d:%02d" % (when[1] // 60, when[1] % 60)


ICON_W = 13              # the weather and drink views: a picture in columns 1-13, the temperature after it
DEGREE = ("11", "11")


def degrees(icon_w, txt, col, clock=None):
    """A temperature right of a picture icon_w columns wide: large if it fits, with a small degree
    sign; under the time of day in small faint digits if clock is given ('14:35')."""
    import graph as g
    import look
    room = g.W - icon_w - 2
    y = 4
    if clock:
        g._text(icon_w + 2 + (room - g._text_width(clock)) // 2, 1, clock, g.DIM)
        y = 7
    font = look.BIG if look.width(txt, look.BIG) + 3 <= room else look.MID
    width = look.width(txt, font) + 3
    x = icon_w + 2 + (room - width) // 2
    look.text(x, y, txt, col, font)
    g._glyph(x + width - 2, y, DEGREE, col)


def _centre(width):
    import graph as g
    return g.GRAPH_X + (g.W - g.GRAPH_X - width) // 2


def big(readings, stale, low, high, unit, when):
    """The value in large digits with the trend arrow, and with a known time the time of day in
    small faint digits under it; a free row at the top, between and at the bottom."""
    import graph as g
    import look
    txt, col, face_col, _, direction = g._now(readings, stale, low, high, unit)
    arrow = None if stale or not readings else g.ARROWS[direction]
    font = look.BIG if readings else look.MID
    width = look.width(txt, font) + (7 if arrow else 0)
    x = _centre(width)
    y = 4 if when is None else 1
    look.text(x, y, txt, col, font)
    if arrow:
        g._glyph(x + width - 5, y, arrow, face_col)
    if when is not None:
        t = hhmm(when)
        g._text(_centre(g._text_width(t)), 10, t, g.DIM)


def night_clock(pair, low, high, unit, when):
    """At night: the time in large light-grey digits and the value small under it, in its zone's
    colour (grey when stale); with two people both values, the first person's on the left.
    pair: [(readings, stale), ...]. The night palette dims it all."""
    import graph as g
    import look
    t = hhmm(when)
    look.text(_centre(look.width(t, look.BIG)), 1, t, g.LIGHT)
    parts = []
    for readings, stale in pair:
        txt, col, face_col, _, _ = g._now(readings, stale, low, high, unit)
        parts.append((txt, g.GRAY if stale else face_col))
    gap = 4
    x = _centre(sum(g._text_width(txt) for txt, _ in parts) + gap * (len(parts) - 1))
    for txt, col in parts:
        g._text(x, 10, txt, col)
        x += g._text_width(txt) + gap


def letter(who, y):
    """The shown person's letter at the left edge, row y (light grey for the first, mint for the
    second), over a dimmed patch so it reads on top of the bars. who: (index, letter) or None."""
    if who is None or not who[1]:
        return
    import graph as g
    g._veil(g.GRAPH_X, y, 4, 6)
    g.pyxel.text(g.GRAPH_X, y, who[1], g.MINT if who[0] else g.LIGHT)


SUN = ("..1..", ".111.", "11111", ".111.", "..1..")


def tir(readings, low, high, shift=False, when=None, who=None, row=None):
    """The share of the graph's readings in range, with a low / in range / high bar under it;
    with a known time, the bar stands at the right edge and the time of day is under the share
    (and the person's letter beside it). row: (text, colour, True with a small sun) in the clock's
    place, or None (sun.Light.row)."""
    import graph as g
    import look
    vals = [v for _, v in readings]
    n = len(vals)
    lo = len([v for v in vals if v < low])
    hi = len([v for v in vals if v > high])
    txt = "%d%%" % int(round(100.0 * (n - lo - hi) / n))
    wide = look.width(txt, look.BIG)
    if when is not None:
        right = g.W - 4                                 # columns 29-30 hold the bar
        x = g.GRAPH_X + (right - g.GRAPH_X - wide) // 2
        look.text(max(x, g.GRAPH_X), 1, txt, g.WHITE)
        t, col, sun = row or (hhmm(when), g.DIM, False)
        if who is not None:
            sun = False                                 # the letter needs the room
        x = g.GRAPH_X + (right - g.GRAPH_X - g._text_width(t) - (7 if sun else 0)) // 2 + 1
        if sun:
            g._glyph(x, 10, SUN, col)
            x += 7
        g._text(x, 10, t, col)
        letter(who, 10)
        span = g.H - 2
        lo_px, hi_px = _parts(span, lo, hi, n)
        for i in range(span):                           # low at the bottom, high at the top
            c = g.RED if i < lo_px else (6 if i >= span - hi_px else 4)
            g.pyxel.line(g.W - 3, g.H - 2 - i, g.W - 2, g.H - 2 - i, c)
        return
    x = _centre(wide)
    look.text(max(x, g.GRAPH_X + 4) if shift else x, 2, txt, g.WHITE)       # room for the letter
    span = g.W - g.GRAPH_X - 2
    lo_px, hi_px = _parts(span, lo, hi, n)
    for i in range(span):
        c = g.RED if i < lo_px else (6 if i >= span - hi_px else 4)
        g.pyxel.line(g.GRAPH_X + 1 + i, 13, g.GRAPH_X + 1 + i, g.H - 2, c)


def _parts(span, lo, hi, n):
    """How many of the bar's pixels are low and high: at least one for any time spent there."""
    return (max(1 if lo else 0, int(round(span * lo / n))), max(1 if hi else 0, int(round(span * hi / n))))
