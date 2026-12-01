"""Checks of the mug code under CPython, with stand-ins for micropyxel, requests and maopaoBleApp.

    python3 -m unittest discover -s tests        (or: npm test)

Covers the parts a reviewer cares about: how the Dexcom login is handled, which settings are
accepted, when the mug stops asking Dexcom, how often it polls, and when values turn grey.
Nothing here touches the network.
"""

import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MPY = os.path.join(HERE, "..", "mpy")
sys.path.insert(0, os.path.join(HERE, "stubs"))
sys.path.insert(0, MPY)

import micropyxel  # noqa: E402  (stub)
import requests  # noqa: E402  (stub)

MINUTE = 60000
NOW = 1796100000000           # a synced clock, epoch ms
CLOCK = {"now": NOW / 1000, "ticks": 0}


def fake_time():
    return CLOCK["now"]


# MicroPython's time has ticks_*; CPython's does not. The mug code reads both through `time`.
time.time = fake_time
time.ticks_ms = lambda: CLOCK["ticks"]
time.ticks_add = lambda a, b: a + b
time.ticks_diff = lambda a, b: a - b


def load_main():
    """Run mpy/__main__.py without its final main() call and return its globals."""
    with open(os.path.join(MPY, "__main__.py")) as f:
        source = f.read()
    source = source.replace("\nmain()\n", "\n")
    scope = {"__name__": "glukosmugg_main"}
    exec(compile(source, "__main__.py", "exec"), scope)
    scope["graph"].setup()
    return scope


def dexcom_ok(readings_mgdl, newest_age_min=1, step_min=5):
    """A Dexcom Share stand-in that logs in and returns readings ending `newest_age_min` ago."""
    newest = NOW - newest_age_min * MINUTE

    def handler(url, body):
        if "AuthenticatePublisherAccount" in url:
            return 200, '"account-id"'
        if "LoginPublisherAccountById" in url:
            return 200, '"session-id"'
        values = []
        for i, mgdl in enumerate(reversed(readings_mgdl)):
            values.append({"WT": "Date(%d)" % (newest - i * step_min * MINUTE), "Value": mgdl})
        return 200, values
    return handler


def dexcom_wrong_password(url, body):
    return 500, '{"Code":"AccountPasswordInvalid","Message":"bad"}'


class MugTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cwd = os.getcwd()
        os.chdir(self.dir)                       # settings.json is written here
        CLOCK.update(now=NOW / 1000, ticks=0)
        requests.calls.clear()
        requests.handler = None
        self.m = load_main()

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.dir)

    def send(self, settings):
        path = os.path.join(self.dir, "incoming.json")
        with open(path, "w") as f:
            json.dump(settings, f)
        return self.m["apply_settings"](path, {})

    def login(self, **extra):
        values = {"username": "tester@example.com", "password": "s3cret-pass", "region": "eu",
                  "unit": "mmol", "low": 70, "high": 180}
        values.update(extra)
        return self.send(values)

    # ------------------------------------------------------------ credentials
    def test_password_never_leaves_the_mug(self):
        self.login()
        state = self.m["read_state"]()
        self.assertTrue(state["configured"])
        self.assertEqual(state["user"], "te***@example.com")
        self.assertNotIn("s3cret-pass", json.dumps(state))
        self.assertNotIn("password", state)

    def test_saved_only_in_settings_json(self):
        self.login()
        with open("settings.json") as f:
            saved = json.load(f)
        self.assertEqual(saved["password"], "s3cret-pass")    # stored on the mug, documented
        self.assertEqual(sorted(os.listdir(self.dir)), ["incoming.json", "settings.json"])

    def test_empty_fields_keep_the_stored_login(self):
        self.login(seeThrough=70)
        self.send({"unit": "mgdl"})
        with open("settings.json") as f:
            saved = json.load(f)
        self.assertEqual((saved["username"], saved["password"]), ("tester@example.com", "s3cret-pass"))
        self.assertEqual((saved["unit"], saved["seeThrough"]), ("mgdl", 70))

    def test_forget_removes_the_login(self):
        self.login()
        self.m["forget"]({}, None)
        self.assertFalse(os.path.exists("settings.json"))
        self.assertEqual(self.m["read_state"]()["status"], "setup")

    # ------------------------------------------------------------ validation
    def test_invalid_settings_are_rejected_and_nothing_changes(self):
        self.login()
        with open("settings.json") as f:
            before = f.read()
        for bad in ({"region": "mars"}, {"unit": "kg"}, {"low": 30}, {"high": 500},
                    {"low": 180, "high": 70}, {"seeThrough": 150}, {"seeThrough": -1}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send(bad)
        with open("settings.json") as f:
            self.assertEqual(f.read(), before)

    def test_login_required_on_first_save(self):
        with self.assertRaises(ValueError):
            self.send({"unit": "mmol"})

    # ------------------------------------------------------------ Dexcom
    def test_wrong_password_stops_all_retries(self):
        self.login()
        requests.handler = dexcom_wrong_password
        self.m["fetch"]()
        self.assertEqual(self.m["read_state"]()["status"], "auth")
        calls = len(requests.calls)
        CLOCK["ticks"] += 60 * MINUTE
        self.assertFalse(self.m["due"]())                  # never asks again by itself
        self.assertEqual(len(requests.calls), calls)
        self.login(password="new-pass")                    # until new settings arrive
        self.assertTrue(self.m["due"]())

    def test_polls_once_per_sensor_reading(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130], newest_age_min=1)
        self.m["fetch"]()
        state = self.m["read_state"]()
        self.assertEqual((state["status"], state["mgdl"]), ("ok", 130))
        wait = self.m["next_fetch"] - CLOCK["ticks"]
        self.assertGreaterEqual(wait, 4 * MINUTE)          # never more often than every 4 min
        self.assertLessEqual(wait, 6 * MINUTE)

    def test_a_connected_phone_pauses_polling(self):
        self.login()
        requests.handler = dexcom_ok([120])
        self.m["fetch"]()
        CLOCK["ticks"] += 30 * MINUTE
        self.m["on_connect"](None)
        self.assertFalse(self.m["due"]())
        self.m["on_disconnect"](None, 0)
        self.assertTrue(self.m["due"]())

    # ------------------------------------------------------------ freshness
    def test_old_reading_turns_grey_with_a_clock(self):
        self.login()
        requests.handler = dexcom_ok([120], newest_age_min=5)
        self.m["fetch"]()
        self.assertFalse(self.m["is_stale"]())
        CLOCK["now"] += 12 * 60                            # newest reading now 17 min old
        self.assertTrue(self.m["is_stale"]())
        self.assertTrue(self.m["read_state"]()["stale"])

    def test_old_reading_turns_grey_without_a_clock(self):
        CLOCK["now"] = 5                                   # firmware clock not set yet
        self.login()
        requests.handler = dexcom_ok([120])
        self.m["fetch"]()
        self.assertFalse(self.m["is_stale"]())
        requests.handler = None                            # Dexcom unreachable from here on
        CLOCK["ticks"] += 17 * MINUTE                      # the mug's own timer still runs
        self.m["fetch"]()
        self.assertTrue(self.m["is_stale"]())
        self.assertEqual(self.m["read_state"]()["ageMin"], 17)

    def test_grey_face_and_number_when_stale(self):
        graph = self.m["graph"]
        readings = [(NOW - i * 5 * MINUTE, 120) for i in range(10)][::-1]
        graph.draw(readings, True, 70, 180, "mmol")
        top = set(micropyxel.frame[:7 * 32])
        self.assertIn(graph.GRAY, top)
        self.assertNotIn(graph.WHITE, top)
        graph.draw(readings, False, 70, 180, "mmol")
        top = set(micropyxel.frame[:7 * 32])
        self.assertIn(graph.WHITE, top)

    # ------------------------------------------------------------ see-through panel
    def test_see_through_default_and_setting(self):
        graph = self.m["graph"]
        green = graph.PALETTE[4]
        self.assertEqual(micropyxel.palette[graph.SHADE + 4], graph._shaded(green, 40))
        self.login(seeThrough=70)
        self.assertEqual(micropyxel.palette[graph.SHADE + 4], graph._shaded(green, 70))
        self.assertEqual(self.m["read_state"]()["seeThrough"], 70)

    # ------------------------------------------------------------ countdown bar
    def column0(self):
        return [micropyxel.frame[y * 32] for y in range(16)]

    def test_countdown_bar_fills_from_the_bottom(self):
        graph = self.m["graph"]
        readings = [(NOW - i * 5 * MINUTE, 120) for i in range(72)][::-1]
        for progress, lit in ((None, 0), (0.0, 0), (0.5, 8), (1.0, 16)):
            with self.subTest(progress=progress):
                graph.draw(readings, False, 70, 180, "mmol", progress)
                col = self.column0()
                self.assertEqual(col.count(graph.LIGHT), lit)
                self.assertEqual(col[16 - lit:], [graph.LIGHT] * lit)     # bottom up
                self.assertNotIn(graph.LIGHT, micropyxel.frame[1:32])     # only column 0

    def test_countdown_follows_the_wait_for_the_next_fetch(self):
        self.login()
        self.assertIsNone(self.m["progress"]())                        # nothing scheduled yet
        requests.handler = dexcom_ok([120], newest_age_min=1)
        self.m["fetch"]()
        wait = self.m["next_fetch"] - CLOCK["ticks"]
        self.assertEqual(self.m["progress"](), 0.0)
        CLOCK["ticks"] += wait // 2
        self.assertAlmostEqual(self.m["progress"](), 0.5, places=2)
        CLOCK["ticks"] += wait
        self.assertEqual(self.m["progress"](), 1.0)
        self.m["on_connect"](None)                                     # polling paused
        self.assertIsNone(self.m["progress"]())

    # ------------------------------------------------------------ animation
    def series(self, last, n=72):
        return [(NOW - (n - 1 - i) * 5 * MINUTE, 120) for i in range(n - 1)] + [(NOW, last)]

    def frames(self, readings, count, stale=False):
        for _ in range(count):
            self.m["graph"].draw(readings, stale, 70, 180, "mmol")

    def test_a_new_value_grows_the_newest_bar_from_the_bottom(self):
        graph = self.m["graph"]
        readings = self.series(150)
        self.frames(readings, 20)
        readings = readings[1:] + [(NOW + 5 * MINUTE, 160)]
        self.frames(readings, 1)
        newest = [micropyxel.frame[y * 32 + 31] for y in range(16)]
        self.assertLess(16 - newest.count(graph.BG), 4)          # just started: a short bar
        self.frames(readings, graph.SLIDE_F)
        newest = [micropyxel.frame[y * 32 + 31] for y in range(16)]
        self.assertGreaterEqual(16 - newest.count(graph.BG), 7)  # grown to its value

    def test_wink_only_when_a_value_comes_back_into_range(self):
        graph = self.m["graph"]
        readings = self.series(200)                               # high
        self.frames(readings, 5)
        self.assertFalse(graph._frame < graph._wink_until)
        readings = readings[1:] + [(NOW + 5 * MINUTE, 170)]       # back in range
        self.frames(readings, 1)
        self.assertTrue(graph._frame < graph._wink_until)
        self.frames(readings, graph.WINK_F)
        readings = readings[1:] + [(NOW + 10 * MINUTE, 160)]      # in range to in range
        self.frames(readings, 1)
        self.assertFalse(graph._frame < graph._wink_until)

    def test_asleep_when_stale(self):
        graph = self.m["graph"]
        self.frames(self.series(120), 10, stale=True)
        top = micropyxel.frame[:7 * 32]
        self.assertGreaterEqual(top.count(graph.GRAY), 10)        # closed eyes, number and z
        self.assertNotIn(graph.WHITE, top)

    def test_views_cycle_and_a_new_value_shows_the_graph(self):
        graph = self.m["graph"]
        readings = self.series(120)
        seen = []
        for _ in range(2 * (graph.GRAPH_F + graph.VIEW_F) + 1):
            graph.draw(readings, False, 70, 180, "mmol")
            if not seen or seen[-1] != graph.view():
                seen.append(graph.view())
        self.assertEqual(seen, ["graph", "big", "graph", "tir", "graph"])
        while graph.view() != "big":
            graph.draw(readings, False, 70, 180, "mmol")
        graph.draw(readings[1:] + [(NOW + 5 * MINUTE, 125)], False, 70, 180, "mmol")
        self.assertEqual(graph.view(), "graph")

    def test_time_in_range_view(self):
        graph = self.m["graph"]
        readings = [(NOW - i * 5 * MINUTE, v) for i, v in enumerate([60] * 10 + [120] * 80 + [200] * 10)][::-1]
        graph.reset()
        graph._view_at = -(2 * graph.GRAPH_F + graph.VIEW_F)      # straight to the TIR view
        graph._newest = readings[-1][0]
        graph.draw(readings, False, 70, 180, "mmol")
        self.assertEqual(graph.view(), "tir")
        bar = [micropyxel.frame[15 * 32 + x] for x in range(1, 32)]
        self.assertEqual((bar.count(graph.RED), bar.count(4), bar.count(6)), (3, 25, 3))


if __name__ == "__main__":
    unittest.main()
