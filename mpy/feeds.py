# feeds.py — one person's glucose on the mug: where it comes from (a source and maybe a backup
# Nightscout site), what came, and when to ask next. Kept apart from __main__.py so each module
# compiles in less memory on the mug; the sources themselves are imported only when used.

import time

CGM_MS = 300000                       # the sensor sends a reading every 5 min
AFTER_MS = 20000                      # ask this long after a reading is due, so it has arrived
MIN_WAIT_MS = 10000                   # never ask again sooner than this
LATE_MS = (20000, 30000, 60000, 120000, 180000)     # a reading is due but not there: ask again
                                      # after 20 s, 30 s, ..., then every 3 min
RETRY_MS = (15000, 30000, 60000, 120000)    # after failures; the last one repeats
AUTH_RETRY_MS = (600000, 1800000, 3600000)  # a login that has worked is rejected: three more tries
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
        self.last_ok = None     # ticks_ms when the newest reading came (ages readings without a clock)
        self.now = True         # fetch at once, even while a phone is connected (new settings)
        self.via_backup = False
        self.quick = 0          # quick retries left after the mug has slept
        self.late = 0           # answers in a row without the reading that was due
        self.rejected = 0       # rejections in a row of a login that has worked before
        self.source_at = None   # ticks_ms before which such a login is left alone (a backup is still asked)
        self.stats = [0, 0, 0, 0, 0]    # answers; failures: no answer, server error, login, other
        self.up = 0             # ms since the start, without the time asleep
        self.up_at = time.ticks_ms()
        self.new_at = None      # self.up when the newest reading came
        self.new_time = None    # the time then, epoch ms or None
        self.asks = 0           # times the source has been asked since then
        self.gap = 0            # the longest time between two new readings, ms
        self.gap_from = None    # when that wait began, epoch ms or None
        self.gap_asks = 0       # times the source was asked during it

    def tick(self):
        """Count the time on, and the wait for a new reading that is still going on."""
        t = time.ticks_ms()
        self.up += time.ticks_diff(t, self.up_at)
        self.up_at = t
        if self.new_at is not None:
            if self.up - self.new_at > self.gap:
                self.gap = self.up - self.new_at
                self.gap_from = self.new_time
                self.gap_asks = self.asks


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


def _kind(e):
    """Which of the feed's failure counts an error belongs to."""
    if getattr(e, "auth", False):
        return 3
    if isinstance(e, OSError):
        return 1                        # no Wi-Fi, no address, a timeout, a broken connection
    return 2 if "HTTP" in str(e) else 4


def _rejected(feed):
    """The source says the login is wrong. Repeated wrong passwords lock accounts, so a login that
    has never worked is not tried again until new settings arrive. One that has worked since the
    start is more likely fine (a server having a bad moment): it gets three more tries, far apart.
    Returns the wait, or None to stop."""
    if feed.last_ok is None or feed.rejected >= len(AUTH_RETRY_MS):
        feed.status = "auth"
        return None
    wait = AUTH_RETRY_MS[feed.rejected]
    feed.rejected += 1
    feed.source_at = time.ticks_add(time.ticks_ms(), wait)
    return wait


def fetch(feed, clock):
    """Ask the person's source; when it fails (or its login was rejected earlier) and the person
    has a backup Nightscout site, ask that instead. clock() gives the time, epoch ms or None. Sets
    the feed's status, readings and next fetch; returns True when readings came."""
    now = clock()
    feed.now = False
    feed.asks += 1
    wait = None
    got = None
    error = None
    if feed.status != "auth" and (feed.source_at is None or time.ticks_diff(time.ticks_ms(), feed.source_at) >= 0):
        feed.source_at = None
        try:
            got = feed.source.readings(now=now)
            feed.status = "ok"
            feed.via_backup = False
            feed.rejected = 0
        except Exception as e:
            error = e
            feed.stats[_kind(e)] += 1
            if getattr(e, "auth", False):
                wait = _rejected(feed)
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
    feed.tick()
    if got is not None:
        feed.stats[0] += 1
        fresh = bool(got) and (not feed.readings or got[-1][0] > feed.readings[-1][0])
        if fresh:
            feed.new_at = feed.up
            feed.new_time = clock()
            feed.asks = 0
        if fresh or feed.last_ok is None:
            feed.last_ok = time.ticks_ms()
        if got or not feed.readings:    # an empty answer does not wipe the graph: it grows old instead
            feed.readings = got
        feed.failures = 0
        feed.quick = 0
        feed.error = ""
        if got:
            print("glucose", got[-1][1], "mg/dL, n =", len(got))
        feed.late = 0 if fresh else feed.late + 1
        wait = poll_wait(got or feed.readings, clock(), feed.late)
    elif feed.status == "auth" and feed.backup is None:
        feed.error = str(error)
    elif wait is not None and feed.backup is None:
        feed.error = str(error)         # rejected, but it has worked: try again much later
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
    if feed.next_fetch is None or feed.rejected:    # already due, or a rejected login: no hurry there
        return
    wait = WAKE_MS
    if feed.readings:
        wait = max(wait, feed.readings[-1][0] + CGM_MS + AFTER_MS - now)
    feed.wait_from = time.ticks_ms()
    if time.ticks_diff(feed.next_fetch, feed.wait_from) > wait:
        feed.next_fetch = time.ticks_add(feed.wait_from, wait)
    feed.quick = WAKE_TRIES
    feed.failures = 0 if feed.last_ok is not None else feed.failures


def poll_wait(got, now, late=0):
    """One call per sensor reading: wait until 20 s after the next reading is due (newest reading +
    5 min). When that moment has passed and the reading is not there, ask again soon, then less and
    less often (LATE_MS); late counts the answers in a row that brought nothing new."""
    if not got or now is None:
        return CGM_MS
    wait = got[-1][0] + CGM_MS + AFTER_MS - now
    if wait < MIN_WAIT_MS:
        wait = LATE_MS[min(max(late - 1, 0), len(LATE_MS) - 1)]
    return min(wait, CGM_MS + AFTER_MS)     # a clock that is behind must not stall the graph
