# config.py — checks the settings the WebApp sends and turns them into what store.py keeps.
# Kept apart from __main__.py so each module compiles in less memory on the mug.
#
# stored settings: {"people": [person, person?], "unit", "low", "high" (mg/dL), "seeThrough",
#   "night", "nightStart", "nightEnd", "nightBright", "nightClock", "eyes" (0 blue, 1 green, 2 brown),
#   "refined" (true: without the face and its friends), "tz", "weather"?, "daylight"?, "steep"?,
#   "right"?}
# weather: {"lat", "lon" (rounded to 2 decimals, about 1 km), "f": true for degrees Fahrenheit}
# daylight: {"lat", "lon"} with the length of the day on; off by default, and then left out
# steep: the tea timer's minutes, 1-10, with it on; off by default, and then left out
# right: the warmest drink that is just right, 45-65 degrees C as the mug shows it; without it 55
# person: {"src": "dexcom" | "libre" | "ns", "name": one letter,
#   dexcom: "user", "pass", "region" (eu | us);  libre: "user", "pass", "idx" (which followed person);
#   ns: "url", "token";  optional "backup": {"url", "token"}, a Nightscout site asked when the
#   main source fails}

import clock
import graph

SOURCES = ("dexcom", "libre", "ns")
NAMES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def migrate(value):
    """Settings from before 1.7 held one Dexcom login at the top level."""
    if "people" not in value and value.get("username") and value.get("password"):
        value["people"] = [{"src": "dexcom", "user": value.pop("username"),
                            "pass": value.pop("password"), "region": value.pop("region", "eu")}]
    return value


def masked(text):
    """'tommy@example.com' -> 'to***@example.com', 'https://my.site.example/' -> 'my.site.example':
    enough to recognise, not to reuse; at most 17 characters."""
    if not text:
        return ""
    if "://" in text:
        out = text.split("://", 1)[1].split("/", 1)[0]
    else:
        at = text.find("@")
        head = text if at < 0 else text[:at]
        out = head[:2] + "***" + ("" if at < 0 else text[at:])
    return out if len(out) <= 17 else out[:16] + "~"


def number(value, name, lo, hi):
    if type(value) not in (int, float) or not (lo <= value <= hi):
        raise ValueError(name + " out of range")
    return float(value)


def _text(value, name, keep="", limit=120):
    value = str(value or "").strip() or keep
    if len(value) > limit:
        raise ValueError(name + " is too long")
    return value


def _url(value, keep):
    url = _text(value, "url", keep, 160)
    if not (url.startswith("https://") or url.startswith("http://")) or "?" in url or " " in url:
        raise ValueError("the Nightscout address must start with https://")
    while url.endswith("/"):
        url = url[:-1]
    return url


def person(new, old, i):
    """One person from the form. Empty secrets keep the stored ones when the source is the same."""
    if not isinstance(new, dict):
        raise ValueError("a person must be an object")
    src = new.get("src", old.get("src", "dexcom"))
    if src not in SOURCES:
        raise ValueError("src must be dexcom, libre or ns")
    same = old if old.get("src") == src else {}
    name = _text(new.get("name"), "name", same.get("name", "") or old.get("name", ""), 1).upper()
    if name and name not in NAMES:
        raise ValueError("name must be one letter or digit")
    out = {"src": src, "name": name or str(i + 1)}
    if src == "ns":
        out["url"] = _url(new.get("url"), same.get("url", ""))
        keep = same.get("token", "") if out["url"] == same.get("url") else ""
        out["token"] = _text(new.get("token"), "token", keep)
    else:
        out["user"] = _text(new.get("user"), "user", same.get("user", ""))
        out["pass"] = str(new.get("pass") or "") or same.get("pass", "")
        if not out["user"] or not out["pass"]:
            raise ValueError("username and password are required")
        if src == "dexcom":
            out["region"] = new.get("region", same.get("region", "eu"))
            if out["region"] not in ("eu", "us"):
                raise ValueError("region must be eu or us")
        else:
            out["idx"] = int(number(new.get("idx", same.get("idx", 0)), "idx", 0, 9))
    backup = new.get("backup", old.get("backup"))     # null removes it; {} keeps the stored site
    if backup is not None and src != "ns":
        if not isinstance(backup, dict):
            raise ValueError("backup must be an object")
        was = old.get("backup") or {}
        url = _url(backup.get("url"), was.get("url", ""))
        keep = was.get("token", "") if url == was.get("url") else ""
        out["backup"] = {"url": url, "token": _text(backup.get("token"), "token", keep)}
    return out


def weather(new, old):
    """None (off) or {lat, lon, f}. The page sends null to switch it off, and may leave out the
    place to keep the stored one."""
    if new is None:
        return None
    if not isinstance(new, dict):
        raise ValueError("weather must be an object or null")
    old = old or {}
    lat = round(number(new.get("lat", old.get("lat")), "lat", -90, 90), 2)
    lon = round(number(new.get("lon", old.get("lon")), "lon", -180, 180), 2)
    f = new.get("f", old.get("f", False))
    if type(f) is not bool:
        raise ValueError("f must be true or false")
    return {"lat": lat, "lon": lon, "f": f}


def daylight(new, places):
    """None (off) or {lat, lon}. Without a place in new it takes the first of places that has one
    (the weather's, or the stored one)."""
    if new is None:
        return None
    if not isinstance(new, dict):
        raise ValueError("daylight must be an object or null")
    for p in [new] + places:
        if isinstance(p, dict) and "lat" in p:
            return {"lat": round(number(p["lat"], "lat", -90, 90), 2),
                    "lon": round(number(p.get("lon"), "lon", -180, 180), 2)}
    raise ValueError("daylight needs a place")


def check(incoming, old):
    """The settings to keep, from what the WebApp sent and what the mug had; ValueError if
    anything is wrong (then nothing changes). Empty secrets keep the stored ones."""
    if not isinstance(incoming, dict):
        raise ValueError("settings must be an object")
    if "username" in incoming or "password" in incoming or "region" in incoming:   # the 1.6 form
        incoming["people"] = [{"src": "dexcom", "user": incoming.get("username"),
                               "pass": incoming.get("password"), "region": incoming.get("region", "eu")}]
    people = incoming.get("people")
    olds = old.get("people") or []
    if people is None:
        people = [{} for _ in olds] or [{}]
    if not isinstance(people, list) or not 1 <= len(people) <= 2:
        raise ValueError("people must hold one or two people")
    people = [person(p, olds[i] if i < len(olds) else {}, i) for i, p in enumerate(people)]
    unit = incoming.get("unit", old.get("unit", "mmol"))
    if unit not in ("mmol", "mgdl"):
        raise ValueError("unit must be mmol or mgdl")
    see = number(incoming.get("seeThrough", old.get("seeThrough", graph.SEE_THROUGH)), "seeThrough", 0, 100)
    night = incoming.get("night", old.get("night", True))
    if night not in (True, False):
        raise ValueError("night must be true or false")
    night_start = int(number(incoming.get("nightStart", old.get("nightStart", clock.NIGHT_START)), "nightStart", 0, 1439))
    night_end = int(number(incoming.get("nightEnd", old.get("nightEnd", clock.NIGHT_END)), "nightEnd", 0, 1439))
    night_clock = incoming.get("nightClock", old.get("nightClock", True))
    if night_clock not in (True, False):
        raise ValueError("nightClock must be true or false")
    night_bright = int(number(incoming.get("nightBright", old.get("nightBright", graph.NIGHT_BRIGHT)), "nightBright", 0, 100))
    eyes = int(number(incoming.get("eyes", old.get("eyes", 0)), "eyes", 0, 2))
    refined = incoming.get("refined", old.get("refined", False))
    if refined not in (True, False):
        raise ValueError("refined must be true or false")
    tz = incoming.get("tz", old.get("tz"))
    if tz is not None:
        if not isinstance(tz, dict) or tz.get("rule") not in ("eu", "us", "none"):
            raise ValueError("tz must have rule eu, us or none")
        tz = {"std": int(number(tz.get("std"), "tz.std", -720, 840)),
              "dst": int(number(tz.get("dst"), "tz.dst", -720, 840)), "rule": tz["rule"]}
    low = number(incoming.get("low", old.get("low", 70)), "low", 40, 200)
    high = number(incoming.get("high", old.get("high", 180)), "high", 80, 400)
    if low >= high:
        raise ValueError("low must be below high")
    value = {"people": people, "unit": unit, "low": low, "high": high, "seeThrough": int(see),
             "night": night, "nightStart": night_start, "nightEnd": night_end,
             "nightBright": night_bright, "nightClock": night_clock, "eyes": eyes, "refined": bool(refined)}
    if tz is not None:
        value["tz"] = tz
    was, had = old.get("weather"), old.get("daylight")
    w = weather(incoming.get("weather", was), was or had)
    if w is not None:
        value["weather"] = w
    d = daylight(incoming.get("daylight", had), [incoming.get("weather"), had, was])
    if d is not None:
        value["daylight"] = d
    steep = incoming.get("steep", old.get("steep"))
    if steep:
        value["steep"] = int(number(steep, "steep", 1, 10))
    right = incoming.get("right", old.get("right"))
    if right:
        value["right"] = int(number(right, "right", 45, 65))
    return value
