# clock.py — local time on the mug, for night mode. The mug's clock is UTC; the settings page
# sends the phone's time zone as standard and summer offsets (minutes east of UTC) plus which
# summer-time rule applies: "eu" (last Sunday of March to last Sunday of October, 01:00 UTC),
# "us" (second Sunday of March to first Sunday of November, 02:00 local) or "none".
# Plain arithmetic on epoch days, so it does not depend on the port's time.gmtime or epoch.

DAY_S = 86400


def days_from_civil(y, m, d):
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z):
    z += 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return y + (m <= 2), m, d


def weekday(days):
    """0 = Sunday."""
    return (days + 4) % 7


def _last_sunday(y, m):
    nxt = days_from_civil(y + (m == 12), 1 if m == 12 else m + 1, 1)
    last = nxt - 1
    return last - weekday(last)


def _nth_sunday(y, m, n):
    first = days_from_civil(y, m, 1)
    return first + (7 - weekday(first)) % 7 + 7 * (n - 1)


def _summer(secs, tz):
    rule = tz.get("rule", "none")
    if rule == "none" or tz["std"] == tz["dst"]:
        return False
    y = civil_from_days(secs // DAY_S)[0]
    if rule == "eu":
        start = _last_sunday(y, 3) * DAY_S + 3600
        end = _last_sunday(y, 10) * DAY_S + 3600
    elif rule == "us":
        start = _nth_sunday(y, 3, 2) * DAY_S + 7200 - tz["std"] * 60
        end = _nth_sunday(y, 11, 1) * DAY_S + 7200 - tz["dst"] * 60
    else:
        return False
    return start <= secs < end


def local_day(now_ms, tz):
    """(local date as days since 1970-01-01, minutes since local midnight 0..1439)."""
    secs = now_ms // 1000
    secs += (tz["dst"] if _summer(secs, tz) else tz["std"]) * 60
    return secs // DAY_S, (secs % DAY_S) // 60


def local_seconds(now_ms, tz):
    """(local date as days since 1970-01-01, seconds since local midnight 0..86399)."""
    secs = now_ms // 1000
    secs += (tz["dst"] if _summer(secs, tz) else tz["std"]) * 60
    return secs // DAY_S, secs % DAY_S


def local_minutes(now_ms, tz):
    """Minutes since local midnight, 0..1439."""
    return local_day(now_ms, tz)[1]


def new_year(day, minutes):
    """The first 20 minutes of 1 January: fireworks, and night mode steps aside."""
    _, m, d = civil_from_days(day)
    return m == 1 and d == 1 and minutes < 20


REPLAY_MIN = 360         # from 06:00 on New Year's Day a tap shows what those asleep missed


def show_year(day):
    """The year the New Year show is about when tried out: all January the one that has just begun,
    after that the next."""
    y, m, _ = civil_from_days(day)
    return y if m == 1 else y + 1


def replay(day, minutes):
    """The year to celebrate once more, from REPLAY_MIN on 1 January to midnight, else None."""
    y, m, d = civil_from_days(day)
    return y if m == 1 and d == 1 and minutes >= REPLAY_MIN else None


COUNT_S = 10             # the big countdown: the last 10 seconds of the year


def to_new_year(day, secs):
    """10 .. 1 during the last COUNT_S seconds of 31 December (seconds left), else None."""
    left = DAY_S - secs
    if left > COUNT_S:
        return None
    _, m, d = civil_from_days(day)
    return left if m == 12 and d == 31 else None


def eve(day, minutes):
    """The last minute of 31 December: night mode steps aside, so the countdown is bright."""
    _, m, d = civil_from_days(day)
    return m == 12 and d == 31 and minutes == 1439


NIGHT_START = 22 * 60    # defaults; both are settings
NIGHT_END = 7 * 60
RAMP = 15                # dims over the 15 minutes before the start, brightens over the 15 after the end


EVENING = 60             # the light grows warmer over the hour before the night starts


def evening_level(minutes, start=NIGHT_START, end=NIGHT_END):
    """0 by day, rising to 1 over the EVENING minutes before the night starts; stays 1 during the
    first half of the night, while night_level takes over. No night, no evening."""
    length = (end - start) % 1440
    if length == 0:
        return 0.0
    since = (minutes - start + EVENING) % 1440
    if since < EVENING:
        return since / EVENING
    return 1.0 if since < EVENING + length // 2 else 0.0


def night_level(minutes, start=NIGHT_START, end=NIGHT_END):
    """0 by day, 1 at night, in between during the ramps. start and end are minutes since local
    midnight; the night may run over midnight. start == end means no night."""
    length = (end - start) % 1440
    if length == 0:
        return 0.0
    if (minutes - start) % 1440 < length:
        return 1.0
    after = (minutes - end) % 1440
    if after < RAMP:
        return 1.0 - after / RAMP
    before = (start - minutes) % 1440
    if before <= RAMP:
        return 1.0 - before / RAMP
    return 0.0
