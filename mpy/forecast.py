# forecast.py — the two columns right of the newest bar: where glucose is heading in 10 and
# 20 minutes if it keeps the slope of the last 20 minutes, drawn as faint grey ghost bars.
# Kept apart from graph.py so each module compiles in less memory on the mug; it draws with
# graph.py's colours, imported when first drawn (graph.py imports this module).


FORECAST_MIN = (10, 20)   # the forecast columns: 10 and 20 minutes ahead
FORECAST_FIT = 20         # from the slope of the last 20 minutes
MAX_SLOPE = 4.0           # mg/dL per minute, at most


def predict(readings):
    """[mg/dL in 10 min, in 20 min] from a straight line through the last 20 minutes (at least
    three readings, no gap over 11 minutes), or None."""
    if len(readings) < 3:
        return None
    t1, v1 = readings[-1]
    pts = [((t - t1) / 60000, v) for t, v in readings[-8:] if t1 - t <= FORECAST_FIT * 60000]
    if len(pts) < 3:
        return None
    for k in range(1, len(pts)):
        if pts[k][0] - pts[k - 1][0] > 11:
            return None
    n = len(pts)
    mt = sum(m for m, _ in pts) / n
    mv = sum(v for _, v in pts) / n
    den = sum((m - mt) * (m - mt) for m, _ in pts)
    if den <= 0:
        return None
    slope = sum((m - mt) * (v - mv) for m, v in pts) / den
    slope = max(-MAX_SLOPE, min(MAX_SLOPE, slope))
    return [max(40.0, min(400.0, v1 + slope * m)) for m in FORECAST_MIN]


def draw(readings, stale, low, high):
    """The two columns right of the newest bar: near-black grey ghost bars with a light-grey top
    at the forecast. Grey is no zone's colour, so the forecast never looks like a measured value
    (and it is left out when the value is old, the only other time the graph turns grey)."""
    import graph as g
    if stale:
        return
    values = predict(readings)
    if values is None:
        return
    for k in range(len(values)):
        v = values[k]
        x = g.GRAPH_X + g.DATA_W + k
        top = g._row(v)
        for y in range(top + 1, g.H):
            g.pyxel.pset(x, y, g.GHOST)
        g.pyxel.pset(x, top, g.LIGHT)
