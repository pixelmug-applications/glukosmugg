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
r = [(1796100000000 - (71 - i) * 300000, 110 + (i % 7)) for i in range(72)]
graph.demo(2027)
for f in range(graph._ny.DEMO_F + 10):
    graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20800, 600))
for m in (0, 1, 5, 19):
    for f in range(150):
        graph.draw(r, False, 70, 180, "mmol", 0.5, 0.0, (20819, m))
assert graph._ny, "the New Year show failed"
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
print("micropython ok")
