# Stand-in for the mug's micropyxel: a 32x16 frame of palette indices, nothing on screen.
width, height = 32, 16
palette = [0] * 255
frame = [0] * (width * height)
texts = []


def init(start_audio=False):
    pass


def destroy():
    pass


def set_palette(colors, start_color=0):
    for i, c in enumerate(colors):
        palette[start_color + i] = c


def cls(col):
    for i in range(len(frame)):
        frame[i] = col
    texts.clear()


def pset(x, y, col):
    if 0 <= x < width and 0 <= y < height:
        frame[y * width + x] = col


def pget(x, y):
    return frame[y * width + x] if 0 <= x < width and 0 <= y < height else 0


def line(x1, y1, x2, y2, col):       # straight lines only, which is all the app draws
    for y in range(min(y1, y2), max(y1, y2) + 1):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            pset(x, y, col)


def rect(x, y, w, h, col):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            pset(xx, yy, col)


def text(x, y, s, col):
    texts.append((x, y, s, col))


def run(update, draw, fps=10):
    pass
