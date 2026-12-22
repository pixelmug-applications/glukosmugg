# theme.py — every colour on the display, and how the display dims: the palette, the copy of it behind
# the see-through panel, the warmer light of the evening and the night.
# Kept apart from graph.py so each module compiles in less memory on the mug; graph.py imports the
# names, so the other modules reach them as graph.WHITE and so on.

import micropyxel as pyxel

# A small set of colours that belong together: emerald, amber and coral over warm whites and greys.
# 0 bg (dark LEDs), 1 the weaker clock, 2 low, 3 skin, 4 in range, 5 eyes, 6 high, 7 sunglasses, 8 white,
# 9 gray, 10 orange, 11 blue, 12 light grey, 13 pink (the critter), 14 mint (its friend),
# 15 near-black grey (the forecast's ghost bars, unlike any measured value)
BASE = [0x000000, 0x5A534A, 0xFF4636, 0xF0B48C, 0x1FCF78, 0x3C8CFF, 0xF8B830, 0x8A4622,
        0xFFF0DC, 0x7C756B, 0xFF861C, 0x4A92FF, 0xBDB4A6, 0xFF8FA6, 0x5CDCC4, 0x24221F]
BG, DIM, RED, SKIN, EYE, SHADES_COL = 0, 1, 2, 3, 5, 7
WHITE, GRAY, AMBER, BLUE, LIGHT, PINK, MINT, GHOST = 8, 9, 10, 11, 12, 13, 14, 15
EYES = (0x3C8CFF, 0x3CDC5A, 0xC47A3A)   # blue, green, brown: EYE is set to one of them

# The curve's tones: low, in range, high, and two steps from emerald toward amber for values in
# range that come near the high limit. There is no step toward low: red should be unmistakable.
NEAR = (0.28, 0.56)                      # how far the two steps have come toward amber
NEAR_AT = (18, 9)                        # ... from this many mg/dL below the limit (1.0 and 0.5 mmol/L)
FILL = (0.08, 0.13, 0.21, 0.31, 0.44)    # the fill, from the bottom up, as parts of the tone's colour
EDGES = (0.08, 0.2, 0.42, 0.7)           # the pixel above a bar: a fifth, two fifths ... of a row
TONES = 5
GRAD_STEPS = len(FILL)
GRAD = len(BASE)        # shade k of tone i is index GRAD + i * GRAD_STEPS + k
PULSE = GRAD + TONES * GRAD_STEPS        # the newest top point; its colour changes every frame
EDGE = PULSE + 1        # edge k of tone i is index EDGE + i * len(EDGES) + k
TRACK = EDGE + TONES * len(EDGES)        # the countdown bar under its tip, and shadows in pictures
TRACK_AMBER = TRACK + 1                  # the same while a backup source is used
SKY = TRACK + 2         # four colours from the top down behind the weather, set by set_sky
SKY_N = 4
TOPS = (2, 4, 6, SKY + SKY_N, SKY + SKY_N + 1)      # the bars' bright edge in each tone
GLINT = SKY + SKY_N + 2                  # the same, lit up by the light that runs along a new curve


def _mix(a, b, t):
    out = 0
    for shift in (16, 8, 0):
        ca, cb = (a >> shift) & 255, (b >> shift) & 255
        out |= int(ca + (cb - ca) * t + 0.5) << shift
    return out


_full = [BASE[2], BASE[4], BASE[6], _mix(BASE[4], BASE[6], NEAR[0]), _mix(BASE[4], BASE[6], NEAR[1])]


def _gradient(parts):
    return [_mix(BASE[BG], c, t) for c in _full for t in parts]


PALETTE = (BASE + _gradient(FILL) + [BASE[4]] + _gradient(EDGES) + [0x35322D, 0x5A2E00]
           + [BASE[BG]] * SKY_N + _full[3:] + [_mix(c, BASE[WHITE], 0.65) for c in _full])

# Behind the face and number the graph shows through a dark panel. "See-through" is how much of
# the graph's brightness remains there: 40 % by default, 0 % is a black panel, 100 % no panel.
# The shaded colours are a second copy of the palette, rebuilt when the setting changes.
SEE_THROUGH = 40              # percent, default
SHADE = len(PALETTE)          # colour i behind the panel is index SHADE + i
SOFT = (0.2, 0.5)             # half-lit corners that make the digits' edges smooth
AA = 2 * SHADE                # base colour i at SOFT[k] is index AA + 2 * i + k
FREE = AA + len(SOFT) * len(BASE)        # the first index nobody uses (newyear.py's gold)
NIGHT_BRIGHT = 40             # brightness at night, percent (a setting)
EVENING_DIM = 0.25            # by the end of the evening, this part of the way to the night's brightness

_see_through = None
_bright = 100           # percent; lower at night
_night_bright = NIGHT_BRIGHT
_warm = 0               # percent: how much of the way to the evening's warm light
_evening = 0.0


def _shaded(rgb, pct):
    r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
    return ((r * pct // 100) << 16) | ((g * pct // 100) << 8) | (b * pct // 100)


def _lit(rgb):
    """A colour as it is shown now: dimmed for the night, with less blue in the evening."""
    r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
    if _warm:
        g = g * (600 - _warm) // 600                    # at most a sixth less green ...
        b = b * (200 - _warm) // 200                    # ... and half the blue
    return ((r * _bright // 100) << 16) | ((g * _bright // 100) << 8) | (b * _bright // 100)


def _apply_palette():
    lit = [_lit(c) for c in PALETTE]
    pyxel.set_palette(lit, 0)
    pyxel.set_palette([_shaded(c, _see_through) for c in lit], SHADE)
    pyxel.set_palette([_mix(0, lit[i], k) for i in range(len(BASE)) for k in SOFT], AA)


def setup():
    global _see_through, _bright, _warm, _evening
    _see_through, _bright, _warm, _evening = SEE_THROUGH, 100, 0, 0.0
    _apply_palette()


def bright():
    return _bright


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


def set_evening(level):
    """0 by day .. 1 at the end of the evening (clock.evening_level); it takes effect in set_night."""
    global _evening
    _evening = max(0.0, min(1.0, level))


def set_night(level):
    """0 by day .. 1 at night: dims the whole palette toward the night brightness, in 5 % steps, and
    makes it warmer in the hour before."""
    global _bright, _warm
    level = max(0.0, min(1.0, level))
    warm = int(round(max(level, _evening) * 20)) * 5
    dim = max(level, _evening * EVENING_DIM)
    now = int(round((100 - (100 - _night_bright) * dim) / 5)) * 5
    if now != _bright or warm != _warm:
        _bright, _warm = now, warm
        _apply_palette()


def pulse(tone, k):
    """The newest top point, at k of its tone's brightness."""
    rgb = _lit(_mix(BASE[BG], _full[tone], k))
    pyxel.set_palette([rgb], PULSE)
    pyxel.set_palette([_shaded(rgb, _see_through)], SHADE + PULSE)


def tone(v, low, high):
    """Which of the curve's tones a value has: 0 low, 1 in range, 2 high, 3-4 in range near the limit."""
    if v < low:
        return 0
    if v > high:
        return 2
    left = high - v
    return 4 if left < NEAR_AT[1] else (3 if left < NEAR_AT[0] else 1)
