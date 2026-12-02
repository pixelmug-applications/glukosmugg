# views.py — the screens that take the graph's place for a moment: the large number with its
# trend arrow (and the time of day under it), the time in range, and the night clock.
# Kept apart from graph.py so each module compiles in less memory on the mug; it draws with
# graph.py's font and colours, imported when first drawn (graph.py imports this module).


def hhmm(when):
    """'14:35' for when = (local day, minutes since local midnight)."""
    return "%02d:%02d" % (when[1] // 60, when[1] % 60)


def _centre(txt, sx=1):
    import graph as g
    return g.GRAPH_X + (g.W - g.GRAPH_X - g._text_width(txt, sx)) // 2


def big(readings, stale, low, high, unit, when):
    """The value in large digits with the trend arrow; with a known time, a little lower and
    with the time of day in small grey digits under it."""
    import graph as g
    txt, col, face_col, _, direction = g._now(readings, stale, low, high, unit)
    arrow = None if stale or not readings else g.ARROWS[direction]
    width = g._text_width(txt, 2) + (7 if arrow else 0)
    x = g.GRAPH_X + (g.W - g.GRAPH_X - width) // 2
    if when is None:
        g._text(x, 1, txt, col, 2, 3)
        if arrow:
            g._glyph(x + width - 5, 5, arrow, face_col)
        return
    g._text(x, 0, txt, col, 2, 2)
    if arrow:
        g._glyph(x + width - 5, 2, arrow, face_col)
    t = hhmm(when)
    g._text(_centre(t), 11, t, g.GRAY)


def night_clock(readings, stale, low, high, unit, when):
    """At night: the time in large light-grey digits and the value small under it, in its zone's
    colour (grey when stale). The night palette dims it all."""
    import graph as g
    t = hhmm(when)
    g._text(_centre(t, 2), 0, t, g.LIGHT, 2, 2)
    txt, col, face_col, _, _ = g._now(readings, stale, low, high, unit)
    g._text(_centre(txt), 11, txt, g.GRAY if stale else face_col)


def tir(readings, low, high):
    """The share of the graph's readings in range, with a low / in range / high bar under it."""
    import graph as g
    vals = [v for _, v in readings]
    n = len(vals)
    lo = len([v for v in vals if v < low])
    hi = len([v for v in vals if v > high])
    pct = int(round(100.0 * (n - lo - hi) / n))
    txt = "%d%%" % pct
    g._text(g.GRAPH_X + (g.W - g.GRAPH_X - g._text_width(txt, 2)) // 2, 1, txt, g.WHITE, 2, 2)
    span = g.W - g.GRAPH_X
    lo_px = int(round(span * lo / n))
    hi_px = int(round(span * hi / n))
    for i in range(span):
        c = g.RED if i < lo_px else (6 if i >= span - hi_px else 4)
        g.pyxel.line(g.GRAPH_X + i, 13, g.GRAPH_X + i, g.H - 1, c)
