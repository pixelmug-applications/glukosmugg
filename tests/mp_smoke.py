# Runs the New Year show and the tea timer under real MicroPython (the unix port), which differs
# from CPython in small ways that only show on the mug: a tuple sliced with a step, for one,
# raises NotImplementedError there. test_mug.py runs this when `micropython` is installed.
import sys
import time

here = __file__.rsplit("/", 1)[0] if "/" in __file__ else "."
sys.path.insert(0, here + "/stubs")
sys.path.insert(0, here + "/../mpy")

import graph  # noqa: E402
import steep  # noqa: E402

graph.setup()
for word in ("WAIT", "SETUP", "LOGIN?", "ERROR"):
    for f in range(60):
        graph.message(word)
    assert graph._splash, "the start picture failed"
r = [(1796100000000 - (71 - i) * 300000, 110 + (i % 7)) for i in range(72)]
graph.demo(2027)
for f in range(graph._ny.DEMO_F + 10):
    graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20800, 600))
for m in (0, 1, 5, 19):
    for f in range(150):
        graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20819, m))
assert graph._ny, "the New Year show failed"
assert graph._replay((20819, 720), True) and graph._ny._demo[1] == 2027
for f in range(40):
    graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20819, 720))
assert graph._replay((20819, 720), True) and graph._ny._demo is None
assert not graph._replay((20819, 720), True)
assert "splash" not in sys.modules
for refined in (True, False):                 # both styles, day, evening and night, values that roll
    graph.set_style(refined)
    for k in range(6):
        r = r[1:] + [(r[-1][0] + 300000, (150, 185, 60, 172, 95, 181)[k])]
        graph.set_evening(k / 5)
        for f in range(25):
            graph.draw(r, k == 5 and f > 12, 70, 180, "mgdl" if k % 2 else "mmol", 0.5, 0.0, (20800, 600))
    graph.draw(r, False, 70, 180, "mmol", 0.5, 1.0, (20800, 100))
    graph.set_evening(0.0)
s = steep.Steep(3)
s.ms = 200
s.start()
graph.set_steep(s)
for f in range(40):
    time.sleep_ms(10)
    graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20800, 600))
assert not s.running()
import drink  # noqa: E402
import look  # noqa: E402
import weather  # noqa: E402


class Sensor:
    def read(self):
        return 60.0


cup = drink.Drink(Sensor())
cup.poll()
sky = weather.Weather(59.33, 18.07)
sky.temp = -6.0
for code in (0, 2, 3, 45, 51, 61, 71, 95):
    sky.code, sky.day = code, not sky.day
    graph.set_weather(sky)
    graph.set_drink(cup)
    for view in ("big", "drink", "weather", "tir"):
        graph.show(view)
        for f in range(10):
            graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20800, 600))
        assert look._view == view

import cgm  # noqa: E402
import feeds  # noqa: E402
import requests  # noqa: E402

T = 1797935945000                             # the fetching: login, times, retries, an expired session
answer = [200]


def dexcom(url, body):
    if "ReadPublisher" not in url:
        return 200, '"an-id"'
    if answer[0] == 0:
        raise OSError(116)
    code, answer[0] = answer[0], 200
    return code, [{"WT": "Date(%d)" % (T - 60000 - i * 300000), "Value": 110} for i in range(72)]


requests.handler = dexcom
requests.date = lambda: "Tue, 22 Dec 2026 10:39:05 GMT"
feed = feeds.Feed({"src": "dexcom", "user": "u", "pass": "p"})


def now():
    return None if cgm.server is None else cgm.server[0] + time.ticks_diff(time.ticks_ms(), cgm.server[1])


for code, came in ((200, True), (500, True), (0, False), (200, True)):
    answer[0] = code
    assert feeds.fetch(feed, now) == came, feed.error
    assert feed.next_fetch is not None
assert cgm.server[0] == T
assert feed.stats == [3, 1, 0, 0, 0], feed.stats
assert abs(time.ticks_diff(feed.next_fetch, time.ticks_ms()) - 260000) < 2000
feeds.woke(feed, now())
print("micropython ok")
