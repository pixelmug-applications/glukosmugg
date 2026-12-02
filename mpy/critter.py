# critter.py — the small pink critter that walks along the top of the curve every few minutes.
# It walks slowly uphill and quickly downhill, takes a run-up and jumps up a steep step, rides a
# sled down a steep slope, sits down for a rest on a flat stretch, and waves to the face as it
# passes (the face winks back). On the day after a good day a friend comes from the other side
# and they meet on the curve with a heart.
#
# Kept apart from graph.py so each module compiles in less memory on the mug. It only does the
# arithmetic: graph.py hands it the bar tops and draws what it returns.

import math

FPS = 10
WALK_EVERY = (240 * FPS, 480 * FPS)   # a walk every 4-8 min
FIRST_WALK = 20 * FPS                 # the first one soon after start
WALK_SPEED = 0.3                      # columns per frame on the flat: about 10 s across
SLED_SPEED = 0.9                      # down a steep slope
CROUCH_F = 4                          # the run-up before a jump ...
JUMP_F = 8                            # ... and the jump
SIT_F = 20
WAVE_F = 18
MEET_F = 25

SPRITES = {   # 3 wide; the critter stands on the row above the bar top
    "a": (".1.", "111", "1.1"),
    "b": (".1.", "111", ".1."),
    "sit": ("...", ".1.", "111"),
    "jump": ("1.1", ".1.", "1.1"),
    "wave": (".11", "11.", "1.1"),
    "sled": (".1.", "111"),
}
SLED = ("...1", "1111")               # under "sled", one row lower, with a curled front
HEART = ("1.1", "111", ".1.")

_x = None             # the critter's column while it walks, else None
_at = FIRST_WALK      # frame of the next walk
_pause = None         # "sit", "wave" or "meet" ...
_pause_until = 0      # ... until this frame
_sat = _waved = _met = _sled = False
_jump = None          # (start frame, from column, to column, from row, to row)
_fx = None            # the friend's column, while it walks
_seed = 777


def _rand(n):
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return (_seed >> 16) % n


def reset():
    global _x, _at, _pause, _pause_until, _sat, _waved, _met, _sled, _jump, _fx
    _x, _at, _pause, _pause_until, _jump, _fx = None, FIRST_WALK, None, 0, None, None
    _sat = _waved = _met = _sled = False


def _top(rows, c):
    return rows[c] if 0 <= c < len(rows) else None


def _decide(frame, rows, c, row, face):
    """Choose what to do at column c; returns the pose and whether the critter moved on."""
    global _x, _pause, _pause_until, _sat, _waved, _met, _sled, _jump
    n = len(rows)
    nxt = _top(rows, c + 1)
    nxt = row if nxt is None else nxt
    prv = _top(rows, c - 1)
    prv = row if prv is None else prv
    if not _waved and c + 3 >= face:                 # just left of the face
        _waved, _pause, _pause_until = True, "wave", frame + WAVE_F
        return "a", False
    if _fx is not None and not _met and _fx - _x <= 4:
        _met, _pause, _pause_until = True, "meet", frame + MEET_F
        return "a", False
    if not _sat and prv == row == nxt and 3 < c < n - 3 and _rand(12) == 0:
        _sat, _pause, _pause_until = True, "sit", frame + SIT_F
        return "sit", False
    dy = nxt - row                                   # rows grow downward: > 0 is downhill
    land = c + 2 if _top(rows, c + 2) is not None else c + 1
    if dy <= -2 and land < n:
        _jump = (frame, _x, land + 0.5, row, rows[land])
        return "sit", False
    _sled = dy >= 2 or (_sled and dy > 0)
    if _sled:
        _x += SLED_SPEED
        return "sled", True
    _x += WALK_SPEED / (1 - dy) if dy < 0 else WALK_SPEED * (1 + min(dy, 2) / 2)
    return "a" if (frame // 2) % 2 else "b", True


def step(frame, rows, face, quiet, friend):
    """Advance one frame. rows: the bar top row per graph column (None where empty); face: the
    graph column of the face's left edge; quiet: do not start a walk now (a stale value, night,
    a new value sliding in); friend: a friend comes along on this walk.
    Returns (draws, greet): draws are (column, row, glyph, kind) with kind "critter", "sled",
    "friend" or "heart"; greet is True while the face should wink back."""
    global _x, _at, _fx, _jump, _sat, _waved, _met, _sled, _pause_until
    n = len(rows)
    if _x is None:
        if frame < _at or quiet or n == 0:
            return [], False
        _x, _jump, _pause_until = 0.0, None, 0
        _sat = _waved = _met = _sled = False
        _fx = n - 0.5 if friend else None
    c = int(_x)
    if c >= n:
        _x = _fx = None
        _at = frame + WALK_EVERY[0] + _rand(WALK_EVERY[1] - WALK_EVERY[0])
        return [], False
    row = rows[c]
    if row is None and _jump is None:
        _x += 1
        return [], False
    greet = moved = False
    y = row - 3 if row is not None else 0
    if _jump is not None:
        f0, x0, x1, r0, r1 = _jump
        age = frame - f0 - CROUCH_F
        pose = "sit"
        if age >= JUMP_F:
            _x, _jump, pose, y = x1, None, "a", r1 - 3
        elif age >= 0:
            t = age / JUMP_F
            _x = x0 + (x1 - x0) * t
            y = int(r0 + (r1 - r0) * t - 4 * math.sin(math.pi * t) + 0.5) - 3
            pose = "jump"
        c = int(_x)
    elif frame < _pause_until:
        pose = "sit" if _pause == "sit" else "a"
        if _pause == "wave":
            pose = "wave" if (frame // 3) % 2 else "a"
            greet = True
    else:
        pose, moved = _decide(frame, rows, c, row, face)
    out = [(c - 1, max(0, y), SPRITES[pose], "critter")]
    if pose == "sled":
        out.append((c - 1, max(0, y) + 1, SLED, "sled"))
    if _fx is not None:
        if moved:
            _fx -= WALK_SPEED
        fc = int(_fx)
        frow = _top(rows, fc)
        if frow is not None:
            walking = moved and (frame // 2) % 2
            out.append((fc - 1, max(0, frow - 3), SPRITES["b" if walking else "a"], "friend"))
            if frame < _pause_until and _pause == "meet":
                top = min(frow, row if row is not None else frow)
                out.append(((c + fc) // 2 - 1, max(0, top - 7), HEART, "heart"))
    return out, greet
