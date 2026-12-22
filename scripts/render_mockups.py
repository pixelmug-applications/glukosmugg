"""Renders the mockup pictures in docs/images from the mug's own drawing code.

The app's MicroPython modules (mpy/) draw into the stand-in micropyxel from tests/stubs, and each
32x16 frame is painted as round LEDs on a drawn mug, so the pictures show exactly what the code
draws. Run it again when the look changes:

    python3 scripts/render_mockups.py          (needs Pillow: pip install pillow)

The glucose values are made up; no account or mug is involved.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "stubs"))
sys.path.insert(0, os.path.join(ROOT, "mpy"))

import micropyxel  # noqa: E402  (the stand-in from tests/stubs)
import graph  # noqa: E402
import views  # noqa: E402
import weather  # noqa: E402
import drink  # noqa: E402
import sun  # noqa: E402

OUT = os.path.join(ROOT, "docs", "images")
NOW = 1796100000000          # epoch ms; any fixed time will do
MIN = 60000
MG = 18.0182                 # mg/dL per mmol/L
DAY = 20425                  # a local day number (days since 1970-01-01), an ordinary Thursday

# The built-in micropyxel font: 3x5 glyphs on a 4-pixel advance. Only what the pictures use.
FONT = {
    "N": ("1.1", "111", "111", "1.1", "1.1"),
    "T": ("111", ".1.", ".1.", ".1.", ".1."),
    "S": (".11", "1..", ".1.", "..1", "11."),
    "E": ("111", "1..", "11.", "1..", "111"),
    "U": ("1.1", "1.1", "1.1", "1.1", "111"),
    "P": ("11.", "1.1", "11.", "1..", "1.."),
    "L": ("1..", "1..", "1..", "1..", "111"),
    "O": ("111", "1.1", "1.1", "1.1", "111"),
    "G": ("111", "1..", "1.1", "1.1", "111"),
    "I": ("111", ".1.", ".1.", ".1.", "111"),
    "R": ("11.", "1.1", "11.", "1.1", "1.1"),
    "?": ("111", "..1", ".1.", "...", ".1."),
}

LED = 13                     # pixels per LED in the pictures
SIDE, TOP, BOTTOM = 40, 104, 92   # mug body around the display
HANDLE = 96


def mmol_series(values):
    """[(epoch_ms, mg/dL)] at 5-minute steps ending NOW, from mmol/L values oldest first."""
    n = len(values)
    return [(NOW - (n - 1 - i) * 5 * MIN, v * MG) for i, v in enumerate(values)]


def smooth(points, n=72):
    """n values through (index, mmol) points, straight between them."""
    out = []
    for i in range(n):
        for (a, va), (b, vb) in zip(points, points[1:]):
            if a <= i <= b:
                out.append(va + (vb - va) * (i - a) / (b - a))
                break
    return out


def pixels():
    """The current frame as RGB tuples, with the stand-in's text drawn in the built-in font."""
    pal = micropyxel.palette
    px = [((pal[c] >> 16) & 255, (pal[c] >> 8) & 255, pal[c] & 255) for c in micropyxel.frame]
    for x, y, s, col in micropyxel.texts:
        c = pal[col]
        rgb = ((c >> 16) & 255, (c >> 8) & 255, c & 255)
        for i, ch in enumerate(s):
            for dy, row in enumerate(FONT.get(ch, ())):
                for dx, bit in enumerate(row):
                    xx, yy = x + i * 4 + dx, y + dy
                    if bit == "1" and 0 <= xx < 32 and 0 <= yy < 16:
                        px[yy * 32 + xx] = rgb
    return px


def mug(px):
    """A drawn black mug, upright, with the 32x16 display of round LEDs and a soft glow."""
    bg = (246, 244, 240)
    dw, dh = 32 * LED, 16 * LED
    bw, bh = dw + 2 * SIDE, dh + TOP + BOTTOM
    x0, y0 = 14, 14
    im = Image.new("RGB", (x0 + bw + HANDLE + 14, y0 + bh + 14), bg)
    d = ImageDraw.Draw(im)
    # the handle: a thick D on the right, behind the body
    hy0, hy1 = y0 + bh * 0.24, y0 + bh * 0.80
    d.rounded_rectangle([x0 + bw - 40, hy0, x0 + bw + HANDLE, hy1], radius=60, fill=(30, 30, 34))
    d.rounded_rectangle([x0 + bw - 4, hy0 + 30, x0 + bw + HANDLE - 32, hy1 - 30], radius=34, fill=bg)
    # the body, its rim and a faint highlight down the left
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=30, fill=(26, 26, 30))
    d.ellipse([x0, y0 - 2, x0 + bw, y0 + 34], fill=(44, 44, 50))
    d.ellipse([x0 + 10, y0 + 5, x0 + bw - 10, y0 + 27], fill=(14, 14, 16))
    for i in range(16):
        v = 26 + 16 - i
        d.line([(x0 + 14 + i, y0 + 40), (x0 + 14 + i, y0 + bh - 24)], fill=(v, v, v + 5))
    ox, oy = x0 + SIDE, y0 + TOP
    d.rounded_rectangle([ox - 10, oy - 10, ox + dw + 10, oy + dh + 10], radius=10, fill=(8, 8, 10))
    glow = Image.new("RGB", im.size, (0, 0, 0))
    g = ImageDraw.Draw(glow)
    for y in range(16):
        for x in range(32):
            c = px[y * 32 + x]
            box = [ox + x * LED + 1, oy + y * LED + 1, ox + (x + 1) * LED - 2, oy + (y + 1) * LED - 2]
            if c == (0, 0, 0):
                d.ellipse(box, fill=(20, 20, 24))
            else:
                d.ellipse(box, fill=c)
                g.ellipse(box, fill=c)
    return _add(im, glow.filter(ImageFilter.GaussianBlur(5)))


def _add(a, b):
    """a + 0.55 * b, clipped: the LEDs' glow on the mug."""
    from PIL import ImageChops
    return ImageChops.add(a, b.point(lambda v: int(v * 0.55)))


def caption(im, text, sub=None):
    """The picture with a caption under it."""
    try:
        font = ImageFont.truetype("Helvetica.ttc", 22)
        small = ImageFont.truetype("Helvetica.ttc", 17)
    except OSError:
        font = small = ImageFont.load_default()
    h = 40 if sub is None else 64
    out = Image.new("RGB", (im.width, im.height + h), (246, 244, 240))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    d.text((24, im.height + 2), text, fill=(30, 30, 34), font=font)
    if sub:
        d.text((24, im.height + 30), sub, fill=(100, 100, 108), font=small)
    return out


def sheet(tiles, cols, path, scale=0.5):
    """Tiles side by side, cols per row, scaled down."""
    tiles = [t.resize((int(t.width * scale), int(t.height * scale)), Image.LANCZOS) for t in tiles]
    w, h = tiles[0].width, max(t.height for t in tiles)
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new("RGB", (cols * w + (cols + 1) * 12, rows * h + (rows + 1) * 12), (246, 244, 240))
    for i, t in enumerate(tiles):
        out.paste(t, (12 + (i % cols) * (w + 12), 12 + (i // cols) * (h + 12)))
    out.save(path, optimize=True)
    print("wrote", os.path.relpath(path, ROOT))


def fresh():
    """A graph that has finished growing in, on the graph view, with the face's eyes open."""
    graph.reset()
    graph.set_eyes(0)
    graph.set_see_through(40)
    graph.GRAPH_F = 10 ** 6                  # stay on the graph, no other views
    graph._shades_at = -10 ** 6              # no sunglasses unless asked for
    graph._blink_at = 10 ** 6                # eyes open
    graph._glance_at = 10 ** 6
    graph._yawn_at = 10 ** 6


def settle(readings, frames=None, stale=False, shades=False, **kw):
    """Draws until the bars have grown in (and the forecast is on), returns the pixels."""
    for _ in range(frames or graph.SLIDE_F + 30):      # past the light that runs along a new curve
        graph.draw(readings, stale, 70, 180, "mmol", 0.55, 0.0, None, **kw)
        graph._blink_at = graph._frame + 10 ** 6
        if not shades:
            graph._shades_at = -10 ** 6
    return pixels()


def main():
    os.makedirs(OUT, exist_ok=True)
    graph.setup()
    graph.critter.step = lambda frame, tops, x, quiet, friend: ((), False)   # no critter in stills

    in_range = mmol_series(smooth([(0, 6.2), (14, 6.6), (24, 9.8), (34, 8.4), (46, 6.0), (58, 5.6), (66, 6.1), (71, 7.0)]))
    rising = mmol_series(smooth([(0, 7.0), (20, 6.4), (40, 7.4), (60, 9.0), (66, 10.6), (71, 12.4)]))
    falling = mmol_series(smooth([(0, 8.2), (30, 7.6), (55, 6.0), (66, 4.6), (71, 3.6)]))
    steady = mmol_series(smooth([(0, 5.9), (20, 6.3), (40, 5.8), (60, 6.1), (71, 6.0)]))
    mixed = mmol_series(smooth([(0, 7.0), (10, 11.8), (18, 12.6), (26, 8.0), (40, 6.2), (48, 3.5), (53, 4.4), (60, 6.5), (71, 7.2)]))

    # ---------------------------------------------------------------- the graph, animated
    fresh()
    graph._blink_at = 30                     # one blink of the eyes
    frames = []
    for f in range(graph.SLIDE_F + 6 + 50):
        graph.draw(in_range, False, 70, 180, "mmol", min(1.0, 0.2 + f / 70), 0.0, None)
        graph._shades_at = -10 ** 6
        if f >= 2:
            frames.append(mug(pixels()))
    small = [fr.resize((fr.width * 3 // 5, fr.height * 3 // 5), Image.LANCZOS)
             .quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE) for fr in frames]
    path = os.path.join(OUT, "graph.gif")
    small[0].save(path, save_all=True, append_images=small[1:], duration=100, loop=0, optimize=True)
    print("wrote", os.path.relpath(path, ROOT))

    # ---------------------------------------------------------------- moods
    tiles = []
    fresh()
    tiles.append(caption(mug(settle(steady)), "In range", "green bars, a calm face"))
    fresh()
    px = settle(steady, frames=graph.SLIDE_F + 30, shades=True)
    tiles.append(caption(mug(px), "Steady in range", "now and then the sunglasses come on"))
    fresh()
    tiles.append(caption(mug(settle(rising)), "High and rising", "amber above the range"))
    fresh()
    tiles.append(caption(mug(settle(falling)), "Low and falling", "red below the range"))
    fresh()
    tiles.append(caption(mug(settle(in_range, stale=True)), "Old value", "grey when the newest value is old"))
    fresh()
    tiles.append(caption(mug(settle(steady, who=(1, "N"))), "Following a second person", "their letter in the corner"))
    sheet(tiles, 3, os.path.join(OUT, "moods.png"))

    # ---------------------------------------------------------------- the other views
    when = (DAY, 14 * 60 + 35)
    light = sun.Light(59.33, 18.07)
    light.set_day(DAY)
    tiles = []
    for name, sub, draw in (
        ("Weather", "a tap shows it, with the time", lambda: weather.draw(8, "partly", "14", "14:35", weather.SKIES["clear"])),
        ("Snow", "sun, moon, clouds, fog, rain, snow, thunder", lambda: weather.draw(8, "snow", "-6", "07:05", weather.SKIES["grey"])),
        ("Time in range", "share of the last 6 hours in range", lambda: views.tir(mixed, 70, 180, False, when, None)),
        ("Length of the day", "by turns with the clock and the change",
         lambda: views.tir(mixed, 70, 180, False, when, None, light.row(sun.CLOCK_F))),
        ("Hot drink", "the mug's own sensor, with new firmware", lambda: drink.draw(9, 64.0, "64", "14:35")),
    ):
        fresh()
        micropyxel.cls(0)
        graph.countdown(0.55)
        draw()
        tiles.append(caption(mug(pixels()), name, sub))
    fresh()
    for _ in range(3):
        graph.draw(steady, False, 70, 180, "mmol", 0.55, 1.0, (DAY, 23 * 60 + 12))
    tiles.append(caption(mug(pixels()), "Night clock", "dimmed, with the value under the time"))
    fresh()
    graph.set_night(0.0)
    graph.message("SETUP")
    tiles.append(caption(mug(pixels()), "SETUP", "before the login is saved from the phone"))
    sheet(tiles, 3, os.path.join(OUT, "views.png"))

    # ---------------------------------------------------------------- eye colours
    tiles = []
    for i, name in enumerate(("Blue eyes", "Green eyes", "Brown eyes")):
        fresh()
        graph.set_eyes(i)
        tiles.append(caption(mug(settle(steady)), name))
    sheet(tiles, 3, os.path.join(OUT, "eyes.png"))

    # ---------------------------------------------------------------- the refined style
    graph.set_style(True)
    tiles = []
    for name, readings, stale in (("In range", in_range, False), ("High and rising", rising, False),
                                  ("Low", falling, False), ("Old value", in_range, True)):
        fresh()
        tiles.append(caption(mug(settle(readings, frames=60, stale=stale)), name))
    sheet(tiles, 4, os.path.join(OUT, "refined.png"), 0.42)

    # ---------------------------------------------------------------- the start and a new value, animated
    fresh()
    frames = []
    for _ in range(48):
        graph.message("WAIT")
        frames.append(mug(pixels()))
    newer = in_range[1:] + [(NOW + 5 * MIN, 7.9 * MG)]
    for readings, n in ((in_range, 45), (newer, 45)):
        for f in range(n):
            graph.draw(readings, False, 70, 180, "mmol", min(1.0, f / 60), 0.0, None)
            frames.append(mug(pixels()))
    graph.set_style(False)
    small = [fr.resize((fr.width * 2 // 5, fr.height * 2 // 5), Image.LANCZOS)
             .quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE) for fr in frames]
    path = os.path.join(OUT, "start.gif")
    small[0].save(path, save_all=True, append_images=small[1:], duration=100, loop=0, optimize=True)
    print("wrote", os.path.relpath(path, ROOT))

    # ---------------------------------------------------------------- one view into the next, animated
    fresh()
    graph.set_eyes(0)
    sky = weather.Weather(59.33, 18.07)
    sky.temp, sky.code, sky.twilight = 2.0, 2, lambda: True      # a few clouds at dawn
    cup = drink.Drink(None)
    cup.temp = 48.0
    graph.set_weather(sky)
    graph.set_drink(cup)
    settle(in_range)
    frames = []
    for name in ("graph", "big", "drink", "weather", "tir"):
        if name != "graph":
            graph.show(name)
        for _ in range(22):
            graph.draw(in_range, False, 70, 180, "mmol", 0.55, 0.0, (DAY, 7 * 60 + 50))
            graph._shades_at = -10 ** 6
            frames.append(mug(pixels()))
    graph.set_weather(None)
    graph.set_drink(None)
    small = [fr.resize((fr.width * 2 // 5, fr.height * 2 // 5), Image.LANCZOS)
             .quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE) for fr in frames]
    path = os.path.join(OUT, "slide.gif")
    small[0].save(path, save_all=True, append_images=small[1:], duration=100, loop=0, optimize=True)
    print("wrote", os.path.relpath(path, ROOT))

    # ---------------------------------------------------------------- New Year, animated
    fresh()
    graph.set_eyes(0)
    graph.demo(2027)                         # the try-out: the countdown, then the new year
    ny = graph._ny
    frames = []
    for f in range(ny.COUNT_F + 90):
        graph.draw(steady, False, 70, 180, "mmol", 0.5, 0.0, None)
        if f >= ny.COUNT_F - 3 * ny.FPS:     # from "3"
            frames.append(mug(pixels()))
    small = [fr.resize((fr.width * 2 // 5, fr.height * 2 // 5), Image.LANCZOS)
             .quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE) for fr in frames]
    path = os.path.join(OUT, "newyear.gif")
    small[0].save(path, save_all=True, append_images=small[1:], duration=100, loop=0, optimize=True)
    print("wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
