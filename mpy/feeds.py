# feeds.py — one person's glucose on the mug: where it comes from (a source and maybe a backup
# Nightscout site), what came, and when to ask next. Kept apart from __main__.py so each module
# compiles in less memory on the mug; the sources themselves are imported only when used.

import time

CGM_MS = 300000                       # the sensor sends a reading every 5 min
AFTER_MS = 20000                      # ask this long after a reading is due, so it has arrived
MIN_GAP_MS = 240000                   # never ask a source more often than every 4 min
RETRY_MS = (30000, 60000, 120000, 300000)   # bounded back-off after failures
START_RETRY_MS = 10000                # until the first fetch has worked (after a power-on the mug
START_TRIES = 12                      # may still be joining Wi-Fi), retry every 10 s, 12 times
WAKE_MS = 3000                        # after a sleep, give Wi-Fi this long before asking
WAKE_TRIES = 6                        # and retry every START_RETRY_MS this many times


class Feed:
    """One person's glucose: where it comes from, what came, and when to ask next."""

    def __init__(self, person):
        self.person = person
        self.source = make_source(person)
        backup = person.get("backup")
        self.backup = make_source(dict(backup, src="ns")) if backup else None
        self.readings = []      # [(epoch_ms, mg_dl)] oldest first
        self.status = "login"   # login | ok | error | auth
        self.error = ""
        self.failures = 0
        self.next_fetch = None  # ticks_ms when the next fetch is due (None = now)
        self.wait_from = None   # ticks_ms when that wait began (for the countdown bar)
        self.last_ok = None     # ticks_ms of the last successful fetch (ages readings without a clock)
        self.now = True         # fetch at once, even while a phone is connected (new settings)
        self.via_backup = False
        self.quick = 0          # quick retries left after the mug has slept


def make_source(person):
    src = person["src"]
    if src == "ns":
        import nightscout
        return nightscout.Nightscout(person["url"], person.get("token", ""))
    if src == "libre":
        import libre
        return libre.LibreLinkUp(person["user"], person["pass"], person.get("idx", 0))
    import dexcom
    return dexcom.DexcomShare(person["user"], person["pass"], person.get("region", "eu"))


def fetch(feed, now):
    """Ask the person's source; when it fails (or its login was rejected earlier) and the person
    has a backup Nightscout site, ask that instead. Sets the feed's status, readings and next
    fetch; returns True when readings came."""
    feed.now = False
    got = None
    error = None
    if feed.status != "auth":
        try:
            got = feed.source.readings(now=now)
            feed.status = "ok"
            feed.via_backup = False
        except Exception as e:
            error = e
            if getattr(e, "auth", False):
                # stop asking until new settings arrive: repeated wrong passwords lock accounts
                feed.status = "auth"
            print(feed.person["src"], "error:", repr(e)[:60])
    if got is None and feed.backup is not None:
        try:
            got = feed.backup.readings(now=now)
            feed.via_backup = True
            if feed.status != "auth":
                feed.status = "ok"
            print("backup used")
        except Exception as e:
            error = e
            print("backup error:", repr(e)[:60])
    if got is not None:
        feed.readings = got
        feed.last_ok = time.ticks_ms()
        feed.failures = 0
        feed.quick = 0
        feed.error = ""
        if got:
            print("glucose", got[-1][1], "mg/dL, n =", len(got))
        wait = poll_wait(got, now)
    elif feed.status == "auth" and feed.backup is None:
        feed.error = str(error)
        wait = None
    else:
        if feed.status != "auth":
            feed.status = "error" if not feed.readings else "ok"
        feed.error = repr(error)[:60]
        if starting(feed):
            wait = START_RETRY_MS
            feed.failures += 1
        elif feed.quick:
            wait = START_RETRY_MS
            feed.quick -= 1
        else:
            wait = RETRY_MS[min(feed.failures - START_TRIES if feed.last_ok is None else feed.failures,
                                len(RETRY_MS) - 1)]
            feed.failures += 1
    feed.wait_from = time.ticks_ms()
    feed.next_fetch = None if wait is None else time.ticks_add(feed.wait_from, wait)
    return got is not None


def starting(feed):
    """True while no fetch has worked yet and the quick retries after a start are not used up:
    the mug may still be joining Wi-Fi or setting its clock, which is not yet an error."""
    return feed.last_ok is None and feed.failures < START_TRIES


def woke(feed, now):
    """The mug has slept (screen off: the app and its ticks stood still, Wi-Fi was off). Ask again
    in a moment if a new reading should have come meanwhile, else when it is due."""
    if feed.next_fetch is None:             # already due, or a rejected login that must not be retried
        return
    wait = WAKE_MS
    if feed.readings:
        wait = max(wait, feed.readings[-1][0] + CGM_MS + AFTER_MS - now)
    feed.wait_from = time.ticks_ms()
    if time.ticks_diff(feed.next_fetch, feed.wait_from) > wait:
        feed.next_fetch = time.ticks_add(feed.wait_from, wait)
    feed.quick = WAKE_TRIES
    feed.failures = 0 if feed.last_ok is not None else feed.failures


def poll_wait(got, now):
    """One call per sensor reading: wait until 20 s after the next reading is due (newest
    reading + 5 min), and never less than 4 min, so it averages one call per 5 min."""
    if not got or now is None:
        return CGM_MS
    wait = got[-1][0] + CGM_MS + AFTER_MS - now
    while wait < MIN_GAP_MS:
        wait += CGM_MS
    return min(wait, CGM_MS + MIN_GAP_MS)   # a clock off by minutes must not stall the graph
