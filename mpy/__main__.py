# GlukosMugg on the mug — fetches glucose directly on the PixelMug S1 and draws the 6-hour graph
# with the current value. No phone or computer is needed once it runs.
#
# With weather switched on it also asks Open-Meteo every 30 minutes for the weather at a chosen
# place, shown as one more short view between the graphs (weather.py). While there is a warm
# drink in the mug, its temperature from the mug's own sensor is one more (drink.py); firmware
# before 142 cannot read the sensor and gives 125 degrees, and then that view never shows.
#
# The length of the day under the time in range is off until switched on; the mug works it out by
# itself from the chosen place (sun.py). So is the tea timer: a ring around the display that fills
# from the moment a hot drink is poured (steep.py).
#
# At New Year the last ten seconds count down and the new year fills the display behind fireworks
# (extras.py); the "newyear" command tries the show out at once.
#
# On firmware 142 and later the bot or the settings page switches on auto-start, so the mug starts
# this app by itself after a power cut. It may then start before Wi-Fi and the clock are up: until
# a first fetch works it shows WAIT (amber) and retries every 10 s for two minutes
# (feeds.START_RETRY_MS) before it says ERROR and falls back to the usual back-off.
#
# While the screen is off (the power button) the firmware pauses this app, its ticks and Wi-Fi, but
# the wall clock moves on (or is set again once Wi-Fi is back). woke() sees that jump and then asks
# for a new value at once instead of waiting out the paused countdown.
#
# Sources: Dexcom Share, LibreLinkUp or a Nightscout site (dexcom.py, libre.py, nightscout.py;
# only the ones in use are imported). A person can also have a Nightscout site as a backup, asked
# when the main source fails. The mug can follow two people: it switches between them, shows
# each one's letter, and stays on the one who is low.
#
# The settings are sent from the Bubble WebApp over Bluetooth (BleAppService "GlukosMugg",
# config "settings") and kept in the mug's NVS flash (store.py), which survives a reinstall and
# Studio's device-code updates. They never pass through a server.
#
# One loop does everything: BLE is polled every frame; a source is asked (a blocking HTTPS call
# of a few seconds) except during the first minutes after a phone has connected (HOLD_MS), plus one
# immediate test right after new settings arrive so the form can say whether they work.

import json
import time

import micropyxel as pyxel
from maopaoBleApp import BleAppService

import cgm
import clock
import config
import feeds as feeds_mod
import graph
import store

APP_ID = "GlukosMugg"
VERSION = "1.22.0"   # as in mps.json (a test checks); the settings page shows it, to tell what is installed
UNIX_2000 = 946684800
HOLD_F = 30          # the start picture runs for 3 s before the first (blocking) question to a source
HOLD_MS = 180000     # a phone that connects gets the mug to itself this long, then values are asked for again
SLEPT_MS = 60000     # the wall clock this far ahead of the app's own ticks: the mug has slept

ble = BleAppService(APP_ID)


settings = None      # dict with people, unit, low, high (mg/dL) and the display settings
feeds = []           # one Feed per person
sky = None           # weather.Weather while weather is switched on
light = None         # sun.Light while the length of the day is switched on
cup = None           # drink.Drink while the firmware has the temp module
tea = None           # steep.Steep while the tea timer is switched on
shown = 0            # the person on the display
last_view = "graph"
connected = False
connected_at = 0     # ticks_ms when the phone connected
held = 0             # frames of the start picture so far
mark = None          # (epoch ms, ticks_ms) at the previous frame, to notice a sleep
days = {}            # local day -> [readings, in range], today and yesterday, for the critter's friend
counted = 0          # epoch ms of the newest reading counted in days
GOOD_DAY = 0.7       # a good day: at least 70 % of yesterday's readings in range ...
GOOD_DAY_N = 200     # ... out of at least this many (288 in a full day)


# ---------------------------------------------------------------- clock and settings
def now_ms():
    """UTC epoch ms, or None while it is not known. The time from the latest answer of a server,
    counted on with the mug's own ticks, goes before the mug's clock, which can be off after a
    restart or a sleep (cgm.heard)."""
    if cgm.server is not None:
        return cgm.server[0] + time.ticks_diff(time.ticks_ms(), cgm.server[1])
    return wall_ms()


def wall_ms():
    """The mug's own clock as UTC epoch ms, or None if the firmware has not synced it yet."""
    t = time.time()
    if t < 1000000000:          # ports with a year-2000 epoch
        t += UNIX_2000
    if t < 1700000000:          # clearly not synced
        return None
    return int(t) * 1000


def load_settings():
    try:
        value = store.load()
    except (OSError, ValueError):
        return None
    if not value:
        return None
    value = config.migrate(value)
    return value if value.get("people") else None


def save_settings(value):
    store.save(value)


def use_settings(value):
    global settings, feeds, shown, sky, light, tea
    settings = value
    graph.set_eyes((value or {}).get("eyes", 0))
    graph.set_style((value or {}).get("refined", False))
    graph.set_see_through((value or {}).get("seeThrough", graph.SEE_THROUGH))
    graph.set_night_brightness((value or {}).get("nightBright", graph.NIGHT_BRIGHT))
    graph.set_night_clock((value or {}).get("nightClock", True))
    feeds = [feeds_mod.Feed(p) for p in value["people"]] if value else []
    w = (value or {}).get("weather")
    sky = None
    if w:
        import weather
        sky = weather.Weather(w["lat"], w["lon"], w.get("f", False))
    d = (value or {}).get("daylight")
    light = None
    if d:
        import sun
        light = sun.Light(d["lat"], d["lon"])
    m = (value or {}).get("steep")
    tea = None
    if m:
        import steep
        tea = steep.Steep(m)
    graph.set_steep(tea)
    if cup is not None:
        cup.right = (value or {}).get("right", 55)
        cup.fahrenheit = bool(w and w.get("f", False))      # follows the weather's unit
    shown = 0
    days.clear()


# ---------------------------------------------------------------- BLE handlers
def apply_settings(path, meta):
    """config 'settings' from the WebApp: people (one or two) and the display settings."""
    with open(path, "r") as f:
        incoming = json.load(f)
    value = config.check(incoming, settings or {})
    save_settings(value)
    use_settings(value)
    print("settings saved for", ", ".join(p["src"] for p in value["people"]), value["unit"])
    return {"saved": True}


def forget(params, context):
    store.forget()
    use_settings(None)
    print("settings forgotten")
    return {"forgotten": True}


def new_year(params, context):
    """Try out the New Year show now (the countdown, the year, the fireworks)."""
    when = today()
    now = now_ms()
    day = when[0] if when else (now // 86400000 if now else None)
    graph.demo(2027 if day is None else clock.civil_from_days(day)[0] + 1)
    return {"ok": True}


def contact(params, context):
    """How the contact with the first person's source has been since the start, for the settings page:
    [minutes, answers, no answer, server errors, rejected logins, other errors, longest wait for a
    new reading in minutes, Wi-Fi signal in dBm or None, seconds the mug's own clock is ahead of the
    server's or None, when that longest wait began in epoch minutes or None, times the source was
    asked during it]. Counts and times only, no values and no logins."""
    if not feeds:
        return {"n": None}
    feed = feeds[0]
    feed.tick()
    signal = None
    try:
        import network
        signal = network.WLAN(network.STA_IF).status("rssi")
    except Exception:
        pass
    wall, ahead = wall_ms(), None
    if wall is not None and cgm.server is not None:
        ahead = (wall - now_ms()) // 1000
    return {"n": [feed.up // 60000] + feed.stats + [feed.gap // 60000, signal, ahead,
            None if feed.gap_from is None else feed.gap_from // 60000, feed.gap_asks]}


def age_minutes(feed):
    """Minutes since the person's newest reading, or None without readings.

    With a known time this is the reading's own age, but never less than the time since it came,
    counted with the mug's own timer: a clock that is behind must not make an old value look new.
    Without a known time (for example right after a power cut) that is all there is, so old values
    still turn grey when no new ones come."""
    if not feed.readings:
        return None
    since = None
    if feed.last_ok is not None:
        since = time.ticks_diff(time.ticks_ms(), feed.last_ok) / 60000
    now = now_ms()
    if now is None:
        return since
    age = (now - feed.readings[-1][0]) / 60000
    return age if since is None else max(age, since)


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
    if when is None or clock.new_year(when[0], when[1]) or clock.eve(when[0], when[1]):
        return 0.0                                          # not during the countdown and fireworks
    day, minutes = when
    return clock.night_level(minutes, s.get("nightStart", clock.NIGHT_START), s.get("nightEnd", clock.NIGHT_END))


def evening_level(when):
    """0 by day .. 1 at the end of the hour before the night, while night mode is on: warmer light."""
    s = settings or {}
    if when is None or not s.get("night", True) or clock.new_year(when[0], when[1]) or clock.eve(when[0], when[1]):
        return 0.0
    return clock.evening_level(when[1], s.get("nightStart", clock.NIGHT_START), s.get("nightEnd", clock.NIGHT_END))


def is_stale(feed):
    """True when the newest reading is too old to trust, or its age cannot be told at all."""
    if not feed.readings:
        return False
    age = age_minutes(feed)
    return age is None or age > graph.STALE_MIN


STATE_MAX = 230   # bytes of JSON; larger states make the BLE connection drop right after connecting


def _person_state(feed):
    """[source, who, status, mg/dL, age, backup, letter, region or idx]: source d/l/n, who the
    masked login or site, age in minutes (the page greys values older than graph.STALE_MIN),
    backup 0 none / 1 set / 2 in use."""
    p = feed.person
    value = feed.readings[-1][1] if feed.readings else None
    age = age_minutes(feed)
    return [p["src"][0], config.masked(p.get("user") or p.get("url")), feed.status,
            None if value is None else int(value), None if age is None else min(999, int(age)),
            0 if not feed.backup else (2 if feed.via_backup else 1),
            p.get("name", ""), p.get("region", p.get("idx", 0))]


def read_state():
    """The state the settings page shows. Keep it small (STATE_MAX): only what the page uses,
    each person packed as a list (_person_state), night mode as [on, start, end, brightness,
    clock] with 1/0 for on/off, "s" the see-through percent, "e" the eyes (0 blue, 1 green, 2 brown)
    plus 4 in the refined style,
    weather as 0 off / 1 on in C / 2 on in F, plus 4 with the length of the day on, plus 8 times the
    tea timer's minutes (0-15), plus 128 times the drink's just right temperature in C (0: not set),
    "v" the app's version when there is room. Never a password or token."""
    s = settings or {}
    state = {
        "p": [_person_state(f) for f in feeds],
        "unit": s.get("unit", "mmol"),
        "low": int(s.get("low", 70)),
        "high": int(s.get("high", 180)),
        "s": s.get("seeThrough", graph.SEE_THROUGH),
        "e": s.get("eyes", 0) + (4 if s.get("refined") else 0),
        "night": [int(s.get("night", True)), s.get("nightStart", clock.NIGHT_START),
                  s.get("nightEnd", clock.NIGHT_END), s.get("nightBright", graph.NIGHT_BRIGHT),
                  int(s.get("nightClock", True))],
        "w": (0 if sky is None else (2 if sky.fahrenheit else 1)) + (0 if light is None else 4)
             + 8 * int(s.get("steep", 0)) + 128 * int(s.get("right", 0)),
    }
    if len(json.dumps(state)) + len(VERSION) + 9 <= STATE_MAX:
        state["v"] = VERSION                  # left out when two long logins leave no room
    return state


def on_connect(conn):
    global connected, connected_at
    connected = True
    connected_at = time.ticks_ms()


def busy():
    """True while a phone that has just connected has the mug to itself: a question to a source blocks
    Bluetooth for a few seconds. Not for longer than HOLD_MS, so that neither a page left open nor a
    disconnect the firmware never reported lets the values grow old."""
    return connected and time.ticks_diff(time.ticks_ms(), connected_at) < HOLD_MS


def on_disconnect(conn, reason):
    global connected
    connected = False


# ---------------------------------------------------------------- fetching
def fetch(i=0):
    """Ask person i's source (or its backup); count the first person's days for the friend."""
    feed = feeds[i]
    if feeds_mod.fetch(feed, now_ms) and i == 0:
        count_days(feed.readings)
    try:
        if ble.ready:
            ble.publish_state()
    except Exception as e:                    # the phone went away meanwhile: no reason to stop the app
        print("state not sent:", repr(e)[:40])


def count_days(got):
    """Count the first person's readings per local day, then let the critter's friend come along
    if yesterday was a good day. Kept in memory only: after a restart it takes a full day again."""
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


def due():
    """The index of a person whose source should be asked now, or None."""
    for i, feed in enumerate(feeds):
        if feed.status == "auth" and feed.backup is None:
            continue
        if feed.now:
            return i
        if busy():
            continue
        if feed.next_fetch is None or time.ticks_diff(time.ticks_ms(), feed.next_fetch) >= 0:
            return i
    return None


def progress(i=0):
    """0..1 of the wait until person i's next fetch, for the countdown bar; None while nothing
    is scheduled (a phone has just connected, or the login was rejected)."""
    if i >= len(feeds):
        return None
    feed = feeds[i]
    if busy() or feed.next_fetch is None or feed.wait_from is None:
        return None
    total = time.ticks_diff(feed.next_fetch, feed.wait_from)
    if total <= 0:
        return 1.0
    done = time.ticks_diff(time.ticks_ms(), feed.wait_from)
    return max(0.0, min(1.0, done / total))


def _low(feed):
    return bool(feed.readings) and not is_stale(feed) and feed.readings[-1][1] < settings["low"]


def pick():
    """Which person to show: with two, take turns after each full round of views (graph, large
    number, graph, time in range), but stay on the one who is low while the other is not."""
    global shown, last_view
    have = [i for i, f in enumerate(feeds) if f.readings]
    if len(have) < 2:
        shown = have[0] if have else 0
        return shown
    view = graph.view()
    lows = [i for i in have if _low(feeds[i])]
    if len(lows) == 1:
        shown = lows[0]
    elif last_view == "tir" and view == "graph":
        shown = 1 - shown
    last_view = view
    return shown


# ---------------------------------------------------------------- loop
def woke():
    """Call once per frame. When the wall clock has run on without the app's ticks, the mug has
    slept: ask for new values soon, and let the weather and the drink start afresh."""
    global mark
    now, ticks = wall_ms(), time.ticks_ms()
    before, mark = mark, None if now is None else (now, ticks)
    if before is None or now is None:
        return
    slept = now - before[0] - time.ticks_diff(ticks, before[1])
    if slept < SLEPT_MS:
        return
    print("slept", slept // 60000, "min")
    cgm.server = None                         # it was counted on with the ticks, which stood still
    for feed in feeds:
        feeds_mod.woke(feed, now)
    if sky is not None:
        sky.woke(slept)
    if cup is not None:
        cup.woke()
    if tea is not None:
        tea.stop()


def to_new_year(when):
    """10 .. 1 during the last ten seconds of the year in local time, else None."""
    if when is None or when[1] != 1439:
        return None
    day, secs = clock.local_seconds(now_ms(), settings["tz"])
    return clock.to_new_year(day, secs)


def brew():
    """The tea timer starts when a hot drink is poured, stops when it is poured out, and shows the
    drink once when the tea is ready."""
    if tea is None or cup is None:
        return
    if cup.take_poured():
        tea.start()
        graph.show("drink")
    elif tea.running() and not cup.warm:
        tea.stop()
    if tea.take_done() and cup.warm:
        graph.show("drink")


def update(rt):
    global held
    woke()
    ble.poll()
    ble.process_pending_config(max_items=1)
    if cup is not None:
        cup.poll()
    if held < HOLD_F and not connected:
        held += 1                             # Wi-Fi is seldom up yet; a question stops the picture
        return
    i = due()
    if i is not None:
        fetch(i)
    elif sky is not None and not busy() and sky.due():
        sky.fetch()          # glucose first; the weather only when no source is waiting


def start_cup():
    """The drink's temperature, if the firmware has the temp module (drink.py)."""
    global cup
    try:
        import temp
        try:
            temp.set_unit(temp.CELSIUS)
        except Exception:
            pass
        import drink
        cup = drink.Drink(temp)
    except Exception as e:
        print("no drink temperature:", repr(e)[:40])
        cup = None


def draw(rt):
    graph.set_weather(sky if sky is not None and sky.fresh() else None)
    graph.set_drink(cup if cup is not None and cup.warm else None)
    when = today()
    graph.set_light(light if when is not None else None)
    graph.set_count(to_new_year(when))
    graph.set_evening(evening_level(when))
    if cup is not None and cup.take_jump():
        graph.show("drink")                   # once when it is just right, once when it is cold
    brew()
    feed = feeds[pick()] if feeds else None
    live = bool(feed and feed.readings)
    if live and feed.status == "auth" and feed.backup is None and is_stale(feed):
        live = False                          # no new value will come: say LOGIN?, not grey for ever
    if not live:
        graph.set_night(night_level())        # status words dim at night too
    if not live and graph.party(when, True):
        pass                                  # the countdown and the year even without values
    elif live:
        s = settings
        two = len(feeds) > 1
        other = None
        if two:
            f2 = feeds[1 - shown]
            other = (f2.readings, is_stale(f2)) if f2.readings else None
        graph.draw(feed.readings, is_stale(feed), s["low"], s["high"], s["unit"],
                   progress(shown), night_level(), today(),
                   who=(shown, feed.person.get("name", "")) if two else None,
                   other=other, backup=feed.via_backup)
    elif feed is None:
        graph.message("SETUP")
    elif feed.status == "auth":
        graph.message("LOGIN?", graph.RED)
    elif feed.status == "error" and feeds_mod.starting(feed):
        graph.message("WAIT")                 # just switched on: the start picture until Wi-Fi is up
    elif feed.status == "error":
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
    ble.command("newyear", new_year)
    ble.command("contact", contact)
    pyxel.init(start_audio=False)
    graph.setup()
    try:
        import gc
        gc.collect()                          # room to compile motion.py
        import motion
        graph.set_motion(motion.Motion())     # taps and sand; nothing without a motion sensor
    except Exception as e:
        print("motion error:", repr(e)[:40])
    start_cup()
    use_settings(load_settings())   # after setup: it applies the saved see-through level
    try:
        ble.start()
        pyxel.run(update, draw, fps=10)
    finally:
        ble.deinit()
        pyxel.destroy()


main()
