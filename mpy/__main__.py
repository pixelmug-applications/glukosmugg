# GlukosMugg on the mug — fetches Dexcom Share directly on the PixelMug S1 and draws the
# 6-hour graph with the current value. No phone or computer is needed once it runs.
#
# The Dexcom login is set from the Bubble WebApp over Bluetooth (BleAppService "GlukosMugg",
# config "settings") and kept in settings.json on the mug. It never passes through a server.
# A reinstall may wipe the file; the mug then shows SETUP until the form is sent again.
#
# One loop does everything: BLE is polled every frame; Dexcom is fetched (a blocking HTTPS
# call of a few seconds) only while no phone is connected, plus one immediate test login
# right after new settings arrive so the form can say whether they work.

import json
import os
import time

import micropyxel as pyxel
from maopaoBleApp import BleAppService

import clock
import dexcom
import graph

APP_ID = "GlukosMugg"
SETTINGS = "settings.json"
CGM_MS = 300000                       # the sensor sends a reading every 5 min
AFTER_MS = 20000                      # ask this long after a reading is due, so it has arrived
MIN_GAP_MS = 240000                   # never ask Dexcom more often than every 4 min
RETRY_MS = (30000, 60000, 120000, 300000)   # bounded back-off after failures
UNIX_2000 = 946684800

ble = BleAppService(APP_ID)

settings = None      # dict with username, password, region, unit, low, high (mg/dL)
share = None         # DexcomShare built from settings
readings = []        # [(epoch_ms, mg_dl)] oldest first
status = "setup"     # setup | login | ok | error | auth
last_error = ""
failures = 0
next_fetch = None    # ticks_ms when the next fetch is due (None = now)
wait_from = None     # ticks_ms when that wait began (for the countdown bar)
fetch_now = False    # set by new settings: test the login even while a phone is connected
connected = False
last_ok = None       # ticks_ms of the last successful Dexcom fetch (ages readings without a clock)
days = {}            # local day -> [readings, in range], today and yesterday, for the critter's friend
counted = 0          # epoch ms of the newest reading counted in days
GOOD_DAY = 0.7       # a good day: at least 70 % of yesterday's readings in range ...
GOOD_DAY_N = 200     # ... out of at least this many (288 in a full day)


# ---------------------------------------------------------------- clock and settings
def now_ms():
    """UTC epoch ms, or None if the firmware has not synced the clock yet."""
    t = time.time()
    if t < 1000000000:          # ports with a year-2000 epoch
        t += UNIX_2000
    if t < 1700000000:          # clearly not synced
        return None
    return int(t) * 1000


def load_settings():
    try:
        with open(SETTINGS, "r") as f:
            value = json.load(f)
    except (OSError, ValueError):
        return None
    return value if value.get("username") and value.get("password") else None


def save_settings(value):
    tmp = SETTINGS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(value, f)
    try:
        os.remove(SETTINGS)
    except OSError:
        pass
    os.rename(tmp, SETTINGS)


def use_settings(value):
    global settings, share, readings, status, failures, next_fetch, last_error, last_ok
    settings = value
    last_ok = None
    graph.set_see_through((value or {}).get("seeThrough", graph.SEE_THROUGH))
    graph.set_night_brightness((value or {}).get("nightBright", graph.NIGHT_BRIGHT))
    graph.set_night_clock((value or {}).get("nightClock", True))
    readings = []
    failures = 0
    next_fetch = None
    last_error = ""
    if value is None:
        share = None
        status = "setup"
    else:
        share = dexcom.DexcomShare(value["username"], value["password"], value.get("region", "eu"))
        status = "login"


def masked(user):
    """'tommy@example.com' -> 'to***@example.com' — enough to recognise, not to reuse."""
    if not user:
        return ""
    at = user.find("@")
    head = user if at < 0 else user[:at]
    tail = "" if at < 0 else user[at:]
    return head[:2] + "***" + tail


# ---------------------------------------------------------------- BLE handlers
def _number(value, name, lo, hi):
    if type(value) not in (int, float) or not (lo <= value <= hi):
        raise ValueError(name + " out of range")
    return float(value)


def apply_settings(path, meta):
    """config 'settings' from the WebApp. Empty username/password keep the stored ones."""
    global fetch_now
    with open(path, "r") as f:
        incoming = json.load(f)
    if not isinstance(incoming, dict):
        raise ValueError("settings must be an object")
    old = settings or {}
    username = str(incoming.get("username") or "").strip() or old.get("username", "")
    password = str(incoming.get("password") or "") or old.get("password", "")
    if not username or not password:
        raise ValueError("username and password are required")
    region = incoming.get("region", old.get("region", "eu"))
    unit = incoming.get("unit", old.get("unit", "mmol"))
    if region not in ("eu", "us"):
        raise ValueError("region must be eu or us")
    if unit not in ("mmol", "mgdl"):
        raise ValueError("unit must be mmol or mgdl")
    see = _number(incoming.get("seeThrough", old.get("seeThrough", graph.SEE_THROUGH)), "seeThrough", 0, 100)
    night = incoming.get("night", old.get("night", True))
    if night not in (True, False):
        raise ValueError("night must be true or false")
    night_start = int(_number(incoming.get("nightStart", old.get("nightStart", clock.NIGHT_START)), "nightStart", 0, 1439))
    night_end = int(_number(incoming.get("nightEnd", old.get("nightEnd", clock.NIGHT_END)), "nightEnd", 0, 1439))
    night_clock = incoming.get("nightClock", old.get("nightClock", True))
    if night_clock not in (True, False):
        raise ValueError("nightClock must be true or false")
    night_bright = int(_number(incoming.get("nightBright", old.get("nightBright", graph.NIGHT_BRIGHT)), "nightBright", 0, 100))
    tz = incoming.get("tz", old.get("tz"))
    if tz is not None:
        if not isinstance(tz, dict) or tz.get("rule") not in ("eu", "us", "none"):
            raise ValueError("tz must have rule eu, us or none")
        tz = {"std": int(_number(tz.get("std"), "tz.std", -720, 840)),
              "dst": int(_number(tz.get("dst"), "tz.dst", -720, 840)), "rule": tz["rule"]}
    low = _number(incoming.get("low", old.get("low", 70)), "low", 40, 200)
    high = _number(incoming.get("high", old.get("high", 180)), "high", 80, 400)
    if low >= high:
        raise ValueError("low must be below high")
    value = {"username": username, "password": password, "region": region,
             "unit": unit, "low": low, "high": high, "seeThrough": int(see), "night": night,
             "nightStart": night_start, "nightEnd": night_end, "nightBright": night_bright,
             "nightClock": night_clock}
    if tz is not None:
        value["tz"] = tz
    save_settings(value)
    use_settings(value)
    fetch_now = True
    print("settings saved for", masked(username), region, unit, low, high)
    return {"saved": True}


def forget(params, context):
    try:
        os.remove(SETTINGS)
    except OSError:
        pass
    use_settings(None)
    print("settings forgotten")
    return {"forgotten": True}


def age_minutes():
    """Minutes since the newest reading, or None without readings.

    With a synced clock this is the reading's own age. Without one (for example right after a
    power cut, before the clock is set) it falls back to the time since the last successful
    fetch, counted with the mug's own timer, so old values still turn grey when fetches fail."""
    if not readings:
        return None
    now = now_ms()
    if now is not None:
        return (now - readings[-1][0]) / 60000
    if last_ok is None:
        return None
    return time.ticks_diff(time.ticks_ms(), last_ok) / 60000


def today():
    """(local day, minutes since local midnight), or None without a synced clock or a time zone."""
    tz = (settings or {}).get("tz")
    now = now_ms()
    if tz is None or now is None:
        return None
    return clock.local_day(now, tz)


def local_minutes():
    """Minutes since local midnight, or None without a synced clock or a time zone."""
    when = today()
    return None if when is None else when[1]


def night_level():
    """0 by day .. 1 at night while night mode is on (its hours in local time, 15-minute ramps)."""
    s = settings or {}
    if not s.get("night", True):
        return 0.0
    when = today()
    if when is None or clock.new_year(when[0], when[1]):    # not during the fireworks
        return 0.0
    day, minutes = when
    return clock.night_level(minutes, s.get("nightStart", clock.NIGHT_START), s.get("nightEnd", clock.NIGHT_END))


def is_stale():
    """True when the newest reading is too old to trust, or its age cannot be told at all."""
    if not readings:
        return False
    age = age_minutes()
    return age is None or age > graph.STALE_MIN


STATE_MAX = 230   # bytes of JSON; larger states make the BLE connection drop right after connecting


def read_state():
    """The state the settings page shows. Keep it small (STATE_MAX): only what the page uses,
    night mode packed as [on, start, end, brightness, clock] with 1/0 for on/off. Never the
    password."""
    value = readings[-1][1] if readings else None
    age = age_minutes()
    age = None if age is None else int(age)
    s = settings or {}
    return {
        "configured": settings is not None,
        "user": masked(s.get("username", "")),
        "region": s.get("region", "eu"),
        "unit": s.get("unit", "mmol"),
        "low": int(s.get("low", 70)),
        "high": int(s.get("high", 180)),
        "seeThrough": s.get("seeThrough", graph.SEE_THROUGH),
        "night": [int(s.get("night", True)), s.get("nightStart", clock.NIGHT_START),
                  s.get("nightEnd", clock.NIGHT_END), s.get("nightBright", graph.NIGHT_BRIGHT),
                  int(s.get("nightClock", True))],
        "status": status,
        "mgdl": value,
        "ageMin": age,
        "stale": is_stale(),
    }


def on_connect(conn):
    global connected
    connected = True


def on_disconnect(conn, reason):
    global connected
    connected = False


# ---------------------------------------------------------------- Dexcom
def fetch():
    global readings, status, failures, next_fetch, last_error, fetch_now, last_ok, wait_from
    fetch_now = False
    if share is None or status == "auth":
        return
    try:
        got = share.readings()
        readings = got
        last_ok = time.ticks_ms()
        status = "ok"
        failures = 0
        last_error = ""
        if got:
            print("glucose", got[-1][1], "mg/dL, n =", len(got))
        count_days(got)
        wait = poll_wait(got)
    except dexcom.AuthError as error:
        # stop here until new settings arrive: repeated wrong passwords lock the Dexcom account
        status = "auth"
        last_error = str(error)
        print("dexcom login rejected")
        wait = None
    except Exception as error:
        status = "error" if not readings else "ok"
        last_error = repr(error)[:60]
        print("dexcom error:", last_error)
        wait = RETRY_MS[min(failures, len(RETRY_MS) - 1)]
        failures += 1
    wait_from = time.ticks_ms()
    next_fetch = None if wait is None else time.ticks_add(wait_from, wait)
    if ble.ready:
        ble.publish_state()


def count_days(got):
    """Count readings per local day, then let the critter's friend come along if yesterday was
    a good day. Kept in memory only: after a restart it takes a full day again."""
    global counted
    tz = (settings or {}).get("tz")
    if tz is None or not got:
        return
    low, high = settings["low"], settings["high"]
    for t, v in got:
        if t > counted:
            d = clock.local_day(t, tz)[0]
            if d not in days:
                days[d] = [0, 0]
            days[d][0] += 1
            days[d][1] += 1 if low <= v <= high else 0
    counted = max(counted, got[-1][0])
    newest = clock.local_day(got[-1][0], tz)[0]
    for d in list(days):
        if d < newest - 1:
            del days[d]
    y = days.get(newest - 1)
    graph.set_friend(y is not None and y[0] >= GOOD_DAY_N and y[1] >= GOOD_DAY * y[0])


def poll_wait(got):
    """One Dexcom call per sensor reading: wait until 20 s after the next reading is due
    (newest reading + 5 min), and never less than 4 min, so it averages one call per 5 min."""
    now = now_ms()
    if not got or now is None:
        return CGM_MS
    wait = got[-1][0] + CGM_MS + AFTER_MS - now
    while wait < MIN_GAP_MS:
        wait += CGM_MS
    return min(wait, CGM_MS + MIN_GAP_MS)   # a clock off by minutes must not stall the graph


def due():
    if share is None or status == "auth":
        return False
    if fetch_now:
        return True
    if connected:
        return False
    return next_fetch is None or time.ticks_diff(time.ticks_ms(), next_fetch) >= 0


def progress():
    """0..1 of the wait until the next Dexcom fetch, for the countdown bar; None while
    nothing is scheduled (a phone is connected, or the login was rejected)."""
    if connected or status == "auth" or next_fetch is None or wait_from is None:
        return None
    total = time.ticks_diff(next_fetch, wait_from)
    if total <= 0:
        return 1.0
    done = time.ticks_diff(time.ticks_ms(), wait_from)
    return max(0.0, min(1.0, done / total))


# ---------------------------------------------------------------- loop
def update(rt):
    ble.poll()
    ble.process_pending_config(max_items=1)
    if due():
        fetch()


def draw(rt):
    if not (readings and settings):
        graph.set_night(night_level())        # status words dim at night too
    if readings and settings:
        graph.draw(readings, is_stale(), settings["low"], settings["high"], settings["unit"],
                   progress(), night_level(), today())
    elif status == "setup":
        graph.message("SETUP")
    elif status == "auth":
        graph.message("LOGIN?", graph.RED)
    elif status == "error":
        graph.message("ERROR", graph.RED)
    else:
        graph.message("LOGIN")
    if connected:
        graph.ble_dot()


def main():
    ble.on_connect(on_connect)
    ble.on_disconnect(on_disconnect)
    ble.set_state_provider(read_state)
    ble.config("settings", apply_settings)
    ble.command("forget", forget)
    pyxel.init(start_audio=False)
    graph.setup()
    use_settings(load_settings())   # after setup: it applies the saved see-through level
    try:
        ble.start()
        pyxel.run(update, draw, fps=10)
    finally:
        ble.deinit()
        pyxel.destroy()


main()
