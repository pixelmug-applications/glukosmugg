"""Checks of the mug code under CPython, with stand-ins for micropyxel, requests, maopaoBleApp and esp32.

    python3 -m unittest discover -s tests        (or: npm test)

Covers the parts a reviewer cares about: how the Dexcom login is handled, which settings are
accepted, when the mug stops asking Dexcom, how often it polls, and when values turn grey.
Nothing here touches the network.
"""

import email.utils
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

import esp32  # noqa: E402  (stub)
import micropyxel  # noqa: E402  (stub)
import requests  # noqa: E402  (stub)
import cgm  # noqa: E402
import look  # noqa: E402
import newyear  # noqa: E402
import theme  # noqa: E402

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
        os.chdir(self.dir)                       # settings.json (the fallback) is written here
        esp32.FLASH.clear()
        esp32.FAIL_WRITES = False
        CLOCK.update(now=NOW / 1000, ticks=0)
        requests.calls.clear()
        requests.handler = None
        cgm.server = None
        self.m = load_main()
        self.m["held"] = self.m["HOLD_F"]          # past the start picture
        self.addCleanup(setattr, look, "TURN_F", look.TURN_F)
        look.TURN_F = 0                          # views change at once; the slide has its own tests

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.dir)

    def saved(self):
        """The settings as stored in the mug's NVS."""
        return json.loads(esp32.FLASH[("GlukosMugg", "settings")].decode())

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
        self.assertEqual(len(state["p"]), 1)
        self.assertEqual(state["p"][0][:2], ["d", "te***@example.com"])
        self.assertNotIn("s3cret-pass", json.dumps(state))
        self.assertNotIn("password", state)

    def test_saved_only_in_nvs(self):
        self.login()
        saved = self.saved()
        self.assertEqual(saved["people"][0]["pass"], "s3cret-pass")    # stored on the mug, documented
        self.assertEqual(list(esp32.FLASH), [("GlukosMugg", "settings")])
        self.assertEqual(os.listdir(self.dir), ["incoming.json"])     # no file copy

    def test_settings_survive_a_reinstall(self):
        self.login(seeThrough=70)
        for name in os.listdir(self.dir):                              # the reinstall wipes the files
            os.remove(os.path.join(self.dir, name))
        self.m = load_main()
        value = self.m["load_settings"]()
        self.assertEqual(value["people"][0]["user"], "tester@example.com")
        self.assertEqual(value["seeThrough"], 70)

    def test_old_settings_json_moves_into_nvs(self):
        with open("settings.json", "w") as f:
            json.dump({"people": [{"src": "dexcom", "user": "tester@example.com",
                                   "pass": "s3cret-pass", "region": "eu"}],
                       "unit": "mmol", "low": 70, "high": 180}, f)
        value = self.m["load_settings"]()
        self.assertEqual(value["people"][0]["pass"], "s3cret-pass")
        self.assertEqual(self.saved()["people"][0]["pass"], "s3cret-pass")
        self.assertFalse(os.path.exists("settings.json"))

    def test_without_nvs_the_file_is_used(self):
        store = self.m["store"]
        nvs, store._nvs = store._nvs, None
        try:
            self.login()
            with open("settings.json") as f:
                self.assertEqual(json.load(f)["people"][0]["pass"], "s3cret-pass")
            self.assertEqual(esp32.FLASH, {})
            self.assertEqual(self.m["load_settings"]()["people"][0]["user"], "tester@example.com")
            self.m["forget"]({}, None)
            self.assertFalse(os.path.exists("settings.json"))
        finally:
            store._nvs = nvs

    def test_a_failed_nvs_write_falls_back_to_the_file_without_a_stale_copy(self):
        self.login()
        esp32.FAIL_WRITES = True
        self.send({"unit": "mgdl"})
        self.assertEqual(esp32.FLASH, {})                              # the older copy is gone
        self.assertEqual(self.m["load_settings"]()["unit"], "mgdl")

    def test_a_torn_nvs_blob_is_dropped(self):
        esp32.FLASH[("GlukosMugg", "settings")] = b'{"people": [{"src": "dex'
        self.assertIsNone(self.m["load_settings"]())
        self.assertEqual(esp32.FLASH, {})

    def test_empty_fields_keep_the_stored_login(self):
        self.login(seeThrough=70)
        self.send({"unit": "mgdl"})
        saved = self.saved()
        person = saved["people"][0]
        self.assertEqual((person["user"], person["pass"]), ("tester@example.com", "s3cret-pass"))
        self.assertEqual((saved["unit"], saved["seeThrough"]), ("mgdl", 70))

    def test_forget_removes_the_login(self):
        self.login()
        self.m["forget"]({}, None)
        self.assertEqual(esp32.FLASH, {})
        self.assertFalse(os.path.exists("settings.json"))
        self.assertIsNone(self.m["load_settings"]())
        self.assertEqual(self.m["read_state"]()["p"], [])

    def test_state_stays_small_enough_for_bluetooth(self):
        # 1.4.0 first sent a 283-byte state and the page's connection dropped at once
        self.assertLessEqual(len(json.dumps(self.m["read_state"]())), self.m["STATE_MAX"])
        self.login(username="a.rather.long.name@example-mail.com", night=False,
                   nightStart=1439, nightEnd=1439, nightBright=100, seeThrough=100,
                   tz={"std": -600, "dst": -540, "rule": "us"}, low=199, high=400, unit="mgdl")
        self.m["feeds"][0].status = "error"
        self.m["feeds"][0].readings = [(NOW - 999 * MINUTE, 399)]
        state = self.m["read_state"]()
        self.assertLessEqual(len(json.dumps(state)), self.m["STATE_MAX"], json.dumps(state))

    # ------------------------------------------------------------ validation
    def test_invalid_settings_are_rejected_and_nothing_changes(self):
        self.login()
        before = self.saved()
        for bad in ({"region": "mars"}, {"unit": "kg"}, {"low": 30}, {"high": 500},
                    {"low": 180, "high": 70}, {"seeThrough": 150}, {"seeThrough": -1}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send(bad)
        self.assertEqual(self.saved(), before)

    def test_login_required_on_first_save(self):
        with self.assertRaises(ValueError):
            self.send({"unit": "mmol"})

    # ------------------------------------------------------------ Dexcom
    def test_wrong_password_stops_all_retries(self):
        self.login()
        requests.handler = dexcom_wrong_password
        self.m["fetch"]()
        self.assertEqual(self.m["read_state"]()["p"][0][2], "auth")
        calls = len(requests.calls)
        CLOCK["ticks"] += 60 * MINUTE
        self.assertIsNone(self.m["due"]())                 # never asks again by itself
        self.assertEqual(len(requests.calls), calls)
        self.login(password="new-pass")                    # until new settings arrive
        self.assertEqual(self.m["due"](), 0)

    def test_polls_once_per_sensor_reading(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130], newest_age_min=1)
        self.m["fetch"]()
        state = self.m["read_state"]()
        self.assertEqual(state["p"][0][2:4], ["ok", 130])
        wait = self.m["feeds"][0].next_fetch - CLOCK["ticks"]
        self.assertGreaterEqual(wait, 4 * MINUTE)          # never more often than every 4 min
        self.assertLessEqual(wait, 6 * MINUTE)

    def test_just_switched_on_waits_for_wifi_before_saying_error(self):
        import micropyxel
        feeds = self.m["feeds_mod"]
        self.login()
        requests.handler = None                              # no network yet
        words = []
        for _ in range(feeds.START_TRIES):
            self.m["fetch"]()
            feed = self.m["feeds"][0]
            self.assertEqual(feed.next_fetch - CLOCK["ticks"], feeds.START_RETRY_MS)
            micropyxel.texts.clear()
            self.m["draw"](None)
            words.append(micropyxel.texts[-1][2] if micropyxel.texts else "picture")
            self.assertGreater(sum(1 for c in micropyxel.frame if c), 3)
            CLOCK["ticks"] = feed.next_fetch
        self.assertEqual(set(words[:-1]), {"picture"})     # calm while the mug may be joining Wi-Fi
        self.assertEqual(words[-1], "ERROR")                # then red, after about two minutes
        self.m["fetch"]()
        self.assertEqual(self.m["feeds"][0].next_fetch - CLOCK["ticks"], feeds.RETRY_MS[0])  # normal back-off

    def test_wait_ends_as_soon_as_wifi_is_up(self):
        import micropyxel
        self.login()
        requests.handler = None
        self.m["fetch"]()
        CLOCK["ticks"] = self.m["feeds"][0].next_fetch
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["fetch"]()
        micropyxel.texts.clear()
        self.m["draw"](None)
        self.assertNotIn("WAIT", [t[2] for t in micropyxel.texts])
        self.assertEqual(self.m["read_state"]()["p"][0][2:4], ["ok", 130])

    def test_a_connected_phone_pauses_polling(self):
        self.login()
        requests.handler = dexcom_ok([120])
        self.m["fetch"]()
        CLOCK["ticks"] += 30 * MINUTE
        self.m["on_connect"](None)
        self.assertIsNone(self.m["due"]())
        self.m["on_disconnect"](None, 0)
        self.assertEqual(self.m["due"](), 0)

    def test_a_page_left_open_does_not_stop_the_values(self):
        """A phone gets the mug to itself for three minutes, also when no disconnect is ever reported."""
        self.login()
        requests.handler = dexcom_ok([120])
        self.m["fetch"]()
        CLOCK["ticks"] += 10 * MINUTE
        self.m["on_connect"](None)
        self.assertIsNone(self.m["due"]())
        CLOCK["ticks"] += self.m["HOLD_MS"]
        self.assertEqual(self.m["due"](), 0)

    def test_a_phone_that_goes_away_during_a_fetch_does_not_stop_the_app(self):
        self.login()
        requests.handler = dexcom_ok([120])

        def gone():
            raise OSError("not connected")
        self.m["ble"].ready, self.m["ble"].publish_state = True, gone
        self.m["fetch"]()
        self.assertEqual(self.m["feeds"][0].readings[-1][1], 120)

    # ------------------------------------------------------------ contact with Dexcom
    def dexcom_live(self, late_s=14, headers=True):
        """Dexcom as it is: a reading every 5 minutes on the real time (CLOCK["real"]), there to be
        read late_s seconds after it was taken. self.down cuts the network."""
        CLOCK["real"] = NOW
        self.down = False

        def handler(url, body):
            if self.down:
                raise OSError(116)
            if "Authenticate" in url:
                return 200, '"account-id"'
            if "LoginPublisher" in url:
                return 200, '"session-id"'
            newest = (CLOCK["real"] - late_s * 1000) // (5 * MINUTE) * 5 * MINUTE
            return 200, [{"WT": "Date(%d)" % (newest - i * 5 * MINUTE), "Value": 100 + i % 9} for i in range(72)]
        requests.handler = handler
        requests.date = (lambda: email.utils.formatdate(CLOCK["real"] / 1000, usegmt=True)) if headers else None
        self.addCleanup(setattr, requests, "date", None)
        cgm.server = None

    def run_mug(self, minutes, off_s=0):
        """Run the loop once a second; return the newest reading's real age in minutes, each second."""
        ages = []
        for _ in range(int(minutes * 60)):
            CLOCK["real"] += 1000
            CLOCK["ticks"] += 1000
            CLOCK["now"] = CLOCK["real"] / 1000 + off_s
            self.m["update"](None)
            r = self.m["feeds"][0].readings
            ages.append((CLOCK["real"] - r[-1][0]) / MINUTE if r else None)
        return ages

    def test_every_reading_is_shown_soon_wherever_the_mug_starts(self):
        # up to 1.20.0 a start more than 80 s after a reading left the mug waiting up to 9 min
        for start in range(0, 300, 40):
            for late in (14, 25, 70):
                with self.subTest(start=start, late=late):
                    CLOCK.update(now=NOW / 1000, ticks=0)
                    self.login()
                    self.dexcom_live(late)
                    CLOCK["real"] += start * 1000
                    CLOCK["now"] = CLOCK["real"] / 1000
                    n = len(requests.calls)
                    ages = self.run_mug(40)
                    self.assertLess(max(ages[1:]), 7.5)
                    self.assertLess(len(requests.calls) - n, 40)

    def test_a_clock_that_is_wrong_neither_greys_nor_delays_the_values(self):
        for off in (-1200, -90, 15, 45, 700, 3600):
            with self.subTest(off=off):
                CLOCK.update(now=NOW / 1000 + off, ticks=0)
                self.login()
                self.dexcom_live()
                ages = self.run_mug(20, off)
                self.assertLess(max(ages[1:]), 6)
                self.assertFalse(self.m["is_stale"](self.m["feeds"][0]))
                self.assertLess(abs(self.m["now_ms"]() - CLOCK["real"]), 2000)

    def test_without_the_servers_time_the_mugs_own_clock_is_used(self):
        self.login()
        self.dexcom_live(headers=False)
        ages = self.run_mug(20)
        self.assertLess(max(ages[1:]), 6)
        self.assertEqual(self.m["now_ms"](), self.m["wall_ms"]())

    def test_the_servers_date_is_read(self):
        self.assertEqual(cgm.http_date("Tue, 22 Dec 2026 10:39:05 GMT"), 1797935945000)
        for bad in ("", "yesterday", "Tue, 22 Foo 2026 10:39:05 GMT", None):
            self.assertIsNone(cgm.http_date(bad))

    def test_the_time_is_not_trusted_across_a_sleep(self):
        self.login()
        self.dexcom_live()
        self.run_mug(2)
        self.down = True
        CLOCK["real"] += 60 * MINUTE                             # the ticks stand still
        self.run_mug(0.1)
        self.assertTrue(self.m["is_stale"](self.m["feeds"][0]))
        self.down = False
        self.run_mug(1)
        self.assertFalse(self.m["is_stale"](self.m["feeds"][0]))

    def test_wifi_away_for_a_while_costs_no_new_login(self):
        self.login()
        self.dexcom_live()
        self.run_mug(6)
        self.down = True
        self.run_mug(20)
        self.assertTrue(self.m["is_stale"](self.m["feeds"][0]))
        self.down = False
        n = len(requests.calls)
        self.run_mug(2.1)                                        # back within the longest retry
        self.assertFalse(self.m["is_stale"](self.m["feeds"][0]))
        self.assertTrue(all("ReadPublisher" in u for u, _ in requests.calls[n:]))

    def test_an_expired_or_pushed_out_session_logs_in_again_once(self):
        self.login()
        ok = dexcom_ok([120, 125, 130])
        requests.handler = ok
        self.m["fetch"]()
        for answer in ((500, '{"Code":"SessionIdNotFound"}'), (200, [])):
            with self.subTest(answer=answer):
                first = [True]

                def handler(url, body):
                    if "ReadPublisher" in url and first:
                        first.clear()
                        return answer
                    return ok(url, body)
                requests.handler = handler
                n = len(requests.calls)
                self.m["fetch"]()
                self.assertEqual([u.split("/")[-1].split("?")[0] for u, _ in requests.calls[n:]],
                                 ["ReadPublisherLatestGlucoseValues", "LoginPublisherAccountById",
                                  "ReadPublisherLatestGlucoseValues"])
                self.assertEqual(self.m["feeds"][0].readings[-1][1], 130)

    def test_empty_answers_keep_the_graph_and_do_not_log_in_every_time(self):
        self.login()
        ok = dexcom_ok([120, 125, 130])
        requests.handler = ok
        self.m["fetch"]()
        requests.handler = lambda url, body: (200, []) if "ReadPublisher" in url else ok(url, body)
        self.m["fetch"]()
        n = len(requests.calls)
        self.m["fetch"]()
        self.assertEqual(len(requests.calls) - n, 1)
        self.assertEqual(self.m["feeds"][0].readings[-1][1], 130)
        CLOCK["ticks"] += 17 * MINUTE
        self.assertTrue(self.m["is_stale"](self.m["feeds"][0]))  # and it grows old

    def test_a_login_that_has_worked_is_not_given_up_at_once(self):
        self.login()
        requests.handler = dexcom_ok([120])
        self.m["fetch"]()
        feed = self.m["feeds"][0]
        feed.source.session = None
        requests.handler = dexcom_wrong_password
        n = len(requests.calls)
        for wait in self.m["feeds_mod"].AUTH_RETRY_MS:
            self.m["fetch"]()
            self.assertEqual(feed.next_fetch - CLOCK["ticks"], wait)
            CLOCK["ticks"] = feed.next_fetch
        self.m["fetch"]()
        self.assertEqual((feed.status, len(requests.calls) - n), ("auth", 4))    # four tries in 100 minutes
        self.assertIsNone(self.m["due"]())
        micropyxel.texts.clear()
        self.m["draw"](None)
        self.assertEqual(micropyxel.texts[-1][2], "LOGIN?")      # not grey for ever

    def test_the_contact_is_counted_without_values_or_logins(self):
        self.assertEqual(self.m["contact"](None, None), {"n": None})
        self.login()
        self.dexcom_live()
        self.run_mug(30)
        self.down = True
        self.run_mug(12)
        self.down = False
        self.run_mug(18)
        n = self.m["contact"](None, None)["n"]
        self.assertEqual(n[0], 60)
        self.assertGreaterEqual(n[1], 9)
        self.assertGreater(n[2], 2)
        self.assertEqual(n[3:6], [0, 0, 0])
        self.assertTrue(12 <= n[6] <= 18, n)
        self.assertLessEqual(abs(n[8]), 1)                       # the mug's clock is right here
        self.assertLess(len(json.dumps({"n": n})), 100)
        start = self.m["now_ms"]() // 60000 - 60
        self.assertTrue(24 <= n[9] - start <= 31, n)             # the wait began before the break
        self.assertGreater(n[10], 3)

    def test_the_longest_wait_tells_a_late_source_from_a_silent_mug(self):
        self.login()
        self.dexcom_live()
        self.run_mug(20)
        live = requests.handler
        got = [None]

        def late(url, body):
            if "ReadPublisher" not in url:
                return live(url, body)
            got[0] = got[0] or live(url, body)
            return got[0]                                        # answers, but nothing new
        requests.handler = late
        self.run_mug(36)
        requests.handler = live
        self.run_mug(20)
        n = self.m["contact"](None, None)["n"]
        self.assertEqual(sum(n[2:6]), 0)
        self.assertTrue(34 <= n[6] <= 45, n)
        self.assertGreaterEqual(n[10], 10)                       # the mug kept asking
        self.assertTrue(14 <= n[9] - (self.m["now_ms"]() // 60000 - 76) <= 26, n)

    # ------------------------------------------------------------ freshness
    def test_old_reading_turns_grey_with_a_clock(self):
        self.login()
        requests.handler = dexcom_ok([120], newest_age_min=5)
        self.m["fetch"]()
        self.assertFalse(self.m["is_stale"](self.m["feeds"][0]))
        CLOCK["now"] += 12 * 60                            # newest reading now 17 min old
        self.assertTrue(self.m["is_stale"](self.m["feeds"][0]))
        self.assertGreater(self.m["read_state"]()["p"][0][4], 16)   # the page greys it

    def test_old_reading_turns_grey_without_a_clock(self):
        CLOCK["now"] = 5                                   # firmware clock not set yet
        self.login()
        requests.handler = dexcom_ok([120])
        self.m["fetch"]()
        self.assertFalse(self.m["is_stale"](self.m["feeds"][0]))
        requests.handler = None                            # Dexcom unreachable from here on
        CLOCK["ticks"] += 17 * MINUTE                      # the mug's own timer still runs
        self.m["fetch"]()
        self.assertTrue(self.m["is_stale"](self.m["feeds"][0]))
        self.assertEqual(self.m["read_state"]()["p"][0][4], 17)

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
        self.assertEqual(self.m["read_state"]()["s"], 70)

    # ------------------------------------------------------------ eye colour
    def test_eye_colour_setting_and_skin_coloured_mouth(self):
        graph = self.m["graph"]
        self.login()
        self.assertEqual(micropyxel.palette[graph.EYE], graph.EYES[0])   # blue by default
        self.assertEqual(self.m["read_state"]()["e"], 0)
        for i in (0, 1, 2):                                      # blue, green, brown
            self.send({"eyes": i})
            self.assertEqual(micropyxel.palette[graph.EYE], graph.EYES[i])
            self.assertEqual(micropyxel.palette[graph.SHADE + graph.EYE], graph._shaded(graph.EYES[i], 40))
            self.assertEqual(self.m["read_state"]()["e"], i)
        self.send({"low": 80})                                   # left out: the mug keeps brown
        self.assertEqual(self.m["read_state"]()["e"], 2)
        with self.assertRaises(ValueError):
            self.send({"eyes": 3})
        for last, mood in ((120, "smile"), (250, "flat"), (60, "frown")):
            graph.reset()
            readings = self.series(last)
            self.frames(readings, 30)
            if mood == "smile":                                  # two hours in range: brown shades
                top = [micropyxel.frame[y * 32 + x] for y in (2, 3) for x in range(32)]
                self.assertEqual(top.count(graph.SHADES_COL), 9)
                self.assertNotEqual(micropyxel.palette[graph.SHADES_COL], micropyxel.palette[graph.EYE])
            graph._shades_at = -graph.SHADES_F                   # shades off
            self.frames(readings, 1)
            face = [micropyxel.frame[y * 32 + x] for y in range(8) for x in range(32)]
            self.assertIn(graph.EYE, face, mood)
            mouth = [micropyxel.frame[y * 32 + x] for y in (5, 6) for x in range(32)]
            self.assertIn(graph.SKIN, mouth, mood)
        graph.reset()
        self.frames(self.series(120), 30, stale=True)            # an old value: all grey
        top = set(micropyxel.frame[:7 * 32])
        self.assertNotIn(graph.EYE, top)
        self.assertNotIn(graph.SKIN, top)

    # ------------------------------------------------------------ taps and sand
    def motion(self):
        import g_sensor
        import motion
        graph = self.m["graph"]
        g_sensor.accel[:] = [0.0, 0.0, 1.0]
        g_sensor.events, g_sensor.status = 0, g_sensor.STATUS_OK
        graph.reset()
        m = motion.Motion()
        graph.set_motion(m)
        self.addCleanup(graph.set_motion, None)
        return graph, m, g_sensor

    def draw(self, frame, clock=None):                           # stands in for the weather
        pass

    def test_taps_show_the_weather_and_the_time_in_range_by_turns(self):
        graph, m, gs = self.motion()
        readings = self.series(120)
        self.frames(readings, 20)
        self.assertEqual(graph.view(), "graph")
        gs.events = gs.EVENT_TAP                                 # no weather: the time in range
        self.frames(readings, 1)
        self.assertEqual(graph.view(), "tir")
        self.frames(readings, graph.VIEW_F)
        self.assertEqual(graph.view(), "graph")                  # and the cycle goes on from there
        graph.set_weather(self)                                  # with weather: by turns
        self.addCleanup(graph.set_weather, None)
        seen = []
        for _ in range(4):
            gs.events = gs.EVENT_TAP
            self.frames(readings, 1)
            seen.append(graph.view())
            gs.events = gs.EVENT_TAP                             # too soon after: counts once
            self.frames(readings, 1)
            self.assertEqual(graph.view(), seen[-1])
            self.frames(readings, 5)
        self.assertEqual(seen, ["weather", "tir", "weather", "tir"])
        self.frames(readings, graph.VIEW_F + 1)                  # back on the graph ...
        gs.events = gs.EVENT_TAP
        self.frames(readings, 1)
        self.assertEqual(graph.view(), "weather")                # ... the next tap goes on by turns

    def test_the_weather_and_the_time_in_range_show_the_clock(self):
        graph = self.m["graph"]
        import weather
        right = lambda rows, cols: [micropyxel.frame[y * 32 + x] for y in rows for x in cols]
        micropyxel.cls(0)
        weather.draw(5, "sun", "21", "14:35")
        self.assertIn(graph.DIM, right(range(1, 6), range(15, 32)))     # the time, top right
        self.assertIn(graph.WHITE, right(range(7, 15), range(15, 32)))   # the temperature under it
        micropyxel.cls(0)
        readings = [(NOW - i * 5 * MINUTE, v) for i, v in enumerate([60] * 6 + [130] * 50 + [240] * 16)][::-1]
        graph.views.tir(readings, 70, 180, False, self.at(2026, 12, 2, 14 * 60 + 35))
        self.assertIn(graph.DIM, right(range(10, 15), range(1, 29)))    # the time under the share
        bar = [micropyxel.frame[y * 32 + 30] for y in range(16)]
        self.assertEqual((bar[14], bar[8], bar[1]), (graph.RED, 4, 6))   # low, in range, high
        self.assertEqual((bar[15], bar[0]), (graph.BG, graph.BG))        # with a free row at both ends
        micropyxel.cls(0)
        graph.views.tir(readings, 70, 180)                               # no clock: as before
        self.assertEqual(micropyxel.frame[14 * 32 + 2], graph.RED)

    def test_tipping_the_mug_pours_sand_and_the_bars_grow_back(self):
        graph, m, gs = self.motion()
        readings = self.series(120)
        self.frames(readings, 20)
        before = list(micropyxel.frame)
        gs.events = gs.EVENT_TAP
        self.frames(readings, 1)
        self.assertEqual(graph.view(), "tir")
        gs.accel[:] = [0.7, 0.0, 0.5]                            # tipped to drink
        self.frames(readings, 1)
        self.assertTrue(m.pouring())
        self.assertGreater(m.dust.alive_count(), 50)
        for _ in range(6):
            self.frames(readings, 1)
        self.assertNotEqual(micropyxel.frame, before)
        mouth = [micropyxel.frame[y * 32 + x] for y in (5, 6) for x in range(32)]
        self.assertGreaterEqual(mouth.count(graph.SKIN), 6)      # the gaping mouth
        gs.accel[:] = [0.0, 0.0, 1.0]
        gs.events = gs.EVENT_TAP                                 # setting it down: not a tap
        self.frames(readings, 14)                                # SETTLE_F is 15 frames
        self.assertTrue(m.pouring())                             # not upright long enough yet
        self.frames(readings, 1)
        self.assertFalse(m.pouring())
        self.assertEqual(m.dust.alive_count(), 0)
        self.assertEqual(graph._slide_at, graph._frame)          # the bars grow back
        self.assertEqual(graph.view(), "graph")
        self.assertEqual(m.take_taps(), 0)

    def test_no_motion_sensor_changes_nothing(self):
        graph, m, gs = self.motion()
        gs.status = gs.STATUS_INIT_RUNNING
        gs.accel[:] = [0.7, 0.0, 0.5]
        gs.events = gs.EVENT_TAP
        self.frames(self.series(120), 5)
        self.assertFalse(m.pouring())
        self.assertEqual(graph.view(), "graph")
        gs.status = gs.STATUS_OK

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
                self.assertEqual(col[16 - lit:], ([graph.LIGHT] + [graph.TRACK] * (lit - 1))[:lit])   # bottom up
                self.assertEqual(col[:16 - lit], [graph.BG] * (16 - lit))
                self.assertNotIn(graph.LIGHT, micropyxel.frame[1:32])     # only column 0

    def test_countdown_follows_the_wait_for_the_next_fetch(self):
        self.login()
        self.assertIsNone(self.m["progress"]())                        # nothing scheduled yet
        requests.handler = dexcom_ok([120], newest_age_min=1)
        self.m["fetch"]()
        wait = self.m["feeds"][0].next_fetch - CLOCK["ticks"]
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
        newest = [micropyxel.frame[y * 32 + 29] for y in range(16)]
        self.assertLess(16 - newest.count(graph.BG), 4)          # just started: a short bar
        self.frames(readings, graph.SLIDE_F)
        newest = [micropyxel.frame[y * 32 + 29] for y in range(16)]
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
        bar = [micropyxel.frame[14 * 32 + x] for x in range(1, 32)]
        self.assertEqual((bar.count(graph.RED), bar.count(4), bar.count(6)), (3, 23, 3))

    # ------------------------------------------------------------ the look
    def test_the_pixel_above_a_bar_shows_what_is_left_over(self):
        graph = self.m["graph"]
        step = (graph.Y_HI - graph.Y_LO) / 15                     # one row, in mg/dL
        for part, shade in ((0.0, None), (0.1, None), (0.25, 0), (0.45, 1), (0.65, 2), (0.9, 3)):
            with self.subTest(part=part):
                graph.reset()
                v = graph.Y_LO + (4 + part) * step                # rows 11-15 are full
                flat = [(NOW - (71 - i) * 5 * MINUTE, v) for i in range(72)]
                self.frames(flat, 20)
                column = [micropyxel.frame[y * 32 + 3] for y in range(16)]
                self.assertEqual(column[11], 4)
                self.assertEqual(column[10], graph.BG if shade is None else graph.EDGE + len(graph.EDGES) + shade)
                self.assertEqual(column[9], graph.BG)
        graph.reset()
        for _ in range(20):
            graph.draw(flat, True, 70, 180, "mmol")
        newest = [micropyxel.frame[y * 32 + graph.DATA_W] for y in range(16)]
        self.assertEqual(newest[10:12], [graph.BG, graph.GRAY])   # an old value: grey, no glow

    def test_the_fill_is_darker_than_the_edge_and_fades_downward(self):
        graph = self.m["graph"]
        for zone in range(theme.TONES):
            green = [(c >> 16) + ((c >> 8) & 255) + (c & 255) for c in
                     graph.PALETTE[graph.GRAD + zone * graph.GRAD_STEPS:graph.GRAD + (zone + 1) * graph.GRAD_STEPS]]
            self.assertEqual(green, sorted(green))
        self.assertLess(graph.FREE + len(newyear.GOLDS), 255)   # what the display holds

    def test_every_digit_is_complete_and_the_widest_texts_fit(self):
        for font, rows in ((look.MID, 7), (look.BIG, 8)):
            for ch, (w, bits) in font.items():
                self.assertEqual(len(bits), w * rows, ch)
                self.assertLessEqual(set(bits), set("1ab."), ch)
        for txt in ("22.2", "20.0", "400"):
            self.assertLessEqual(look.width(txt, look.MID) + self.m["graph"].FACE_W + 2, 31)   # face and value
            self.assertLessEqual(look.width(txt, look.BIG) + 7, 31)                            # value and arrow
        self.assertLessEqual(look.width("100%", look.BIG), 28)                                 # beside the bar
        self.assertLessEqual(look.width("00:00", look.BIG), 31)

    def test_the_digits_have_soft_edges_in_their_own_colour(self):
        self.frames(self.series(120), 20)
        soft = {theme.AA + 2 * theme.WHITE, theme.AA + 2 * theme.WHITE + 1}
        self.assertTrue(soft & set(micropyxel.frame))
        r, g, b = (micropyxel.palette[theme.AA + 2 * theme.WHITE + 1] >> k & 255 for k in (16, 8, 0))
        self.assertTrue(100 < r < 150 and r > g > b)              # half of the warm white

    def test_the_curve_warms_toward_the_high_limit_only(self):
        self.assertEqual([theme.tone(v, 70, 180) for v in (60, 70, 75, 120, 161, 163, 172, 180, 181)],
                         [0, 1, 1, 1, 1, 3, 4, 4, 2])
        top = lambda i: theme.PALETTE[theme.TOPS[i]] >> 16         # how red: from emerald to amber
        self.assertTrue(top(1) < top(3) < top(4) < top(2))

    def test_a_growing_bar_has_its_values_colour(self):
        graph = self.m["graph"]
        self.frames(self.series(120), 1)                          # every bar grows from the bottom
        red = set(range(graph.GRAD, graph.GRAD + graph.GRAD_STEPS)) | set(range(graph.EDGE, graph.EDGE + 4)) | {graph.RED}
        self.assertFalse(red & set(micropyxel.frame))

    def test_a_light_runs_along_a_new_curve_once(self):
        graph = self.m["graph"]
        lit = lambda: [x for y in range(16) for x in range(32)
                       if graph.GLINT <= micropyxel.frame[y * 32 + x] < graph.GLINT + theme.TONES]
        readings, at = self.series(120), []
        for _ in range(60):
            self.frames(readings, 1)
            at.append(max(lit() or [0]))
        seen = [x for x in at if x]
        self.assertEqual(seen, sorted(seen))
        self.assertTrue(len(seen) < 20 and seen[-1] == graph.DATA_W, seen)
        readings = readings[1:] + [(NOW + 5 * MINUTE, 121)]
        for _ in range(30):
            self.frames(readings, 1, True)
            self.assertEqual(lit(), [])                           # not over an old value

    def test_only_the_digits_that_changed_roll_over(self):
        self.addCleanup(look.clear)
        def shot(f, s, v, who=None):
            micropyxel.cls(0)
            look.value(f, 2, 1, s, v, 8, who)
            return list(micropyxel.frame)
        look.clear()
        before = shot(0, "7.0", 126)
        self.assertEqual(shot(1, "7.0", 126), before)
        left = lambda f: [f[y * 32 + x] for y in range(16) for x in range(8)]
        moving = [shot(2 + k, "7.2", 130) for k in range(look.ROLL_F + 1)]
        for f in moving:
            self.assertEqual(left(f), left(before))               # "7." stands still
            self.assertEqual(set(f[:32] + f[8 * 32:]), {0})       # nothing outside the digits' rows
        self.assertNotIn(moving[4], (before, moving[-1]))
        look.clear()
        self.assertEqual(shot(50, "7.2", 130), moving[-1])        # and it ends as the plain value
        self.assertEqual(shot(51, "12.4", 223, 1), shot(80, "12.4", 223, 1))    # another person's just appears
        shot(90, "9.9", 178, 1)
        for k in range(12):
            shot(91 + k, "10.1", 182, 1)                          # one digit more

    # ------------------------------------------------------------ the refined style
    def test_the_refined_style_shows_the_value_an_arrow_and_the_curve(self):
        graph = self.m["graph"]
        self.login()
        self.assertEqual(self.m["read_state"]()["e"], 0)          # playful by default
        self.send({"refined": True, "eyes": 2})
        self.addCleanup(graph.set_style, False)
        self.assertEqual(self.m["read_state"]()["e"], 6)
        self.send({"low": 80})
        self.assertTrue(self.m["settings"]["refined"])            # kept
        rising = [(NOW - (71 - i) * 5 * MINUTE, 110 if i < 68 else 110 + (i - 67) * 12) for i in range(72)]
        when = self.at(2026, 12, 24, 600)                         # Christmas Eve: no hat, no snow, no critter
        seen = set()
        for _ in range(900):
            graph.draw(rising, False, 70, 180, "mmol", 0.5, 0.0, when)
            if graph.view() == "graph":
                seen |= set(micropyxel.frame)
        self.assertFalse({graph.SKIN, graph.EYE, graph.SHADES_COL, graph.PINK, graph.RED} & seen)
        self.assertIn(graph.WHITE, seen)
        graph.reset()
        self.frames(rising, 20)
        arrow = [micropyxel.frame[y * 32 + x] for y in range(2, 7) for x in range(18, 31)]
        self.assertGreaterEqual(arrow.count(4), 9)                # rising
        graph.draw(rising, True, 70, 180, "mmol")
        self.assertNotIn(graph.WHITE, micropyxel.frame)           # old: grey, without an arrow
        self.assertNotIn(4, micropyxel.frame[2 * 32:4 * 32])
        self.send({"refined": False})
        self.assertEqual(self.m["read_state"]()["e"], 2)
        with self.assertRaises(ValueError):
            self.send({"refined": 7})

    # ------------------------------------------------------------ the start picture
    def test_the_start_picture_runs_before_the_first_question(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["held"] = 0
        self.m["feeds"][0].next_fetch, self.m["feeds"][0].now = None, False
        requests.calls.clear()
        shots = set()
        for _ in range(self.m["HOLD_F"]):
            self.m["feeds"][0].readings = []
            self.m["update"](None)
            self.m["draw"](None)
            shots.add(tuple(micropyxel.frame))
            self.assertEqual(micropyxel.texts, [])                # no word
        self.assertEqual(requests.calls, [])
        self.assertGreater(len(shots), 20)                        # it moves
        self.m["update"](None)
        self.assertTrue(requests.calls)
        self.m["draw"](None)
        self.assertNotIn("splash", sys.modules)                   # its memory is free again
        self.assertIn(self.m["graph"].WHITE, micropyxel.frame)

    def test_the_start_picture_may_fail(self):
        graph = self.m["graph"]
        sys.modules["splash"] = None                              # "no memory": the import fails
        self.addCleanup(sys.modules.pop, "splash", None)
        self.addCleanup(setattr, graph, "_splash", None)
        graph._splash = None
        graph.message("WAIT")
        self.assertEqual(micropyxel.texts[0][2], "WAIT")
        self.frames(self.series(120), 3)
        self.assertIn(graph.WHITE, micropyxel.frame)

    def test_every_status_word_has_its_picture(self):
        graph = self.m["graph"]
        for word, col in (("SETUP", graph.AMBER), ("LOGIN?", graph.RED), ("ERROR", graph.RED)):
            graph.message(word, col)
            self.assertEqual(micropyxel.texts[0][2:], (word, graph.LIGHT))
            self.assertIn(col, micropyxel.frame)
            self.assertEqual(set(micropyxel.frame[:32]), {0})     # a free row at the top

    # ------------------------------------------------------------ evening
    def test_the_light_grows_warmer_before_the_night(self):
        import clock
        graph = self.m["graph"]
        self.assertEqual([clock.evening_level(m) for m in (12 * 60, 21 * 60, 21 * 60 + 30, 22 * 60, 23 * 60, 6 * 60, 7 * 60 + 5)],
                         [0.0, 0.0, 0.5, 1.0, 1.0, 0.0, 0.0])
        self.assertEqual(clock.evening_level(21 * 60 + 59, 22 * 60, 22 * 60), 0.0)     # no night
        self.login()
        blue = lambda: micropyxel.palette[graph.WHITE] & 255
        red = lambda: micropyxel.palette[graph.WHITE] >> 16
        self.addCleanup(graph.set_evening, 0.0)
        steps = []
        for level in (0.0, 0.5, 1.0):
            graph.set_evening(level)
            graph.set_night(0.0)
            steps.append((red(), blue()))
        self.assertEqual(steps, sorted(steps, reverse=True))
        self.assertGreater(steps[2][0], 200)                      # still bright ...
        self.assertLess(steps[2][1] / steps[2][0], 0.5)           # ... but with little blue
        self.m["settings"]["night"] = False
        self.assertEqual(self.m["evening_level"](self.at(2026, 12, 2, 21 * 60 + 50)), 0.0)

    def test_one_view_slides_into_the_next(self):
        graph = self.m["graph"]
        look.TURN_F = 5
        readings = self.series(120)
        self.frames(readings, 20)
        before = list(micropyxel.frame)
        graph.show("tir")
        moved = []
        for f in range(7):
            graph.draw(readings, False, 70, 180, "mmol", 0.5)
            shot = list(micropyxel.frame)
            gone = [n for n in range(32) if all(shot[y * 32 + x] == before[y * 32 + x + n]
                                                for y in range(16) for x in range(1, 32 - n))]
            moved.append(gone[0])                                 # columns the graph has moved out
            self.assertEqual(shot[8 * 32], graph.LIGHT)           # the countdown bar stays
        self.assertEqual(moved, sorted(moved))
        self.assertTrue(0 < moved[0] < 16, moved)
        look.TURN_F = 0
        graph.draw(readings, False, 70, 180, "mmol", 0.5)
        self.assertEqual(shot, micropyxel.frame)                  # and then it is just the new view

    def test_the_sky_follows_the_place_and_the_weather(self):
        import weather
        w = weather.Weather(59.33, 18.07)
        day = self.m["clock"].days_from_civil(2026, 12, 22) * 86400
        for hour, twilight in ((3, False), (7.7, True), (11, False), (13.8, True), (17, False)):   # UTC
            with self.subTest(hour=hour):
                CLOCK["now"] = day + hour * 3600
                self.assertEqual(w.twilight(), twilight)
        CLOCK["now"] = day + 12 * 3600
        self.assertFalse(weather.Weather(78.2, 15.6).twilight())          # polar night
        self.assertTrue(weather.Weather(-33.87, 151.21).twilight() is False)   # Sydney at 23
        CLOCK["now"] = 1000
        self.assertFalse(w.twilight())                            # no clock yet
        self.assertIs(weather.sky("sun", True, True), weather.SKIES["dawn"])
        self.assertIs(weather.sky("rain", True, True), weather.SKIES["grey"])
        self.assertIs(weather.sky("snow", False, False), weather.SKIES["night"])

    # ------------------------------------------------------------ critter, sunglasses, night
    def test_critter_walks_along_the_curve_and_comes_back_later(self):
        graph = self.m["graph"]
        readings = self.series(120)
        self.frames(readings, 20 * graph.FPS)                     # first walk ~20 s after start
        seen = set()
        for _ in range(400):
            self.frames(readings, 1)
            if graph.critter._x is None and seen:
                break
            if graph.critter._x is not None:
                seen.add(int(graph.critter._x))
                if graph.view() == "graph":
                    self.assertIn(graph.PINK, micropyxel.frame)
        self.assertLessEqual(min(seen), 1)                        # from the left edge
        self.assertGreaterEqual(max(seen), graph.DATA_W - 2)      # across the whole graph
        self.assertIsNone(graph.critter._x)
        self.assertGreaterEqual(graph.critter._at - graph._frame, graph.critter.WALK_EVERY[0])

    def test_critter_walks_in_front_of_the_face_on_a_high_curve(self):
        graph = self.m["graph"]
        readings = [(NOW - (71 - i) * 5 * MINUTE, 250) for i in range(72)]   # tops in row 0
        self.frames(readings, 20 * graph.FPS)
        shown = 0
        for _ in range(300):
            self.frames(readings, 1)
            if graph.critter._x is not None and graph.view() == "graph":
                shown += micropyxel.frame.count(graph.PINK) >= 4
        self.assertGreater(shown, 8 * graph.FPS)                  # in full view most of ~10 s

    def test_no_walk_at_night_or_when_stale(self):
        graph = self.m["graph"]
        for kwargs in ({"stale": True}, {"night": 1.0}):
            graph.reset()
            for _ in range(60 * graph.FPS):
                graph.draw(self.series(120), kwargs.get("stale", False), 70, 180, "mmol",
                           None, kwargs.get("night", 0.0))
            self.assertIsNone(graph.critter._x, kwargs)

    def test_sunglasses_after_two_hours_in_range(self):
        graph = self.m["graph"]
        readings = [(NOW - (71 - i) * 5 * MINUTE, 200 if i < 48 else 120) for i in range(72)]
        self.frames(readings, 2)
        self.assertLess(graph.in_range_minutes(readings, 70, 180), 120)
        self.assertEqual(graph._eyes_state(False)[0] == "shades", False)
        readings = readings[1:] + [(NOW + 5 * MINUTE, 125)]       # now 2 h in range
        self.assertGreaterEqual(graph.in_range_minutes(readings, 70, 180), 120)
        self.frames(readings, 1)
        self.assertEqual(graph._eyes_state(False)[0], "shades")
        self.frames(readings, graph.SHADES_F)
        self.assertNotEqual(graph._eyes_state(False)[0], "shades")

    def test_night_dims_the_display_and_wakes_in_the_morning(self):
        graph = self.m["graph"]
        readings = self.series(120)
        graph.draw(readings, False, 70, 180, "mmol", None, 1.0)
        self.assertEqual(theme.bright(), 40)
        self.assertEqual(micropyxel.palette[graph.WHITE] >> 16, graph._shaded(graph.PALETTE[graph.WHITE], 40) >> 16)
        states = set()
        for _ in range(130 * graph.FPS):
            graph.draw(readings, False, 70, 180, "mmol", None, 1.0)
            states.add(graph._eyes_state(False)[0])
        self.assertIn("yawn", states)
        graph.draw(readings, False, 70, 180, "mmol", None, 0.4)   # morning ramp passes 0.5
        self.assertEqual(graph._eyes_state(False)[0], "wake")
        graph.draw(readings, False, 70, 180, "mmol", None, 0.0)
        self.assertEqual(theme.bright(), 100)

    def test_local_time_follows_summer_time(self):
        clock = self.m["clock"]
        se = {"std": 60, "dst": 120, "rule": "eu"}
        ny = {"std": -300, "dst": -240, "rule": "us"}
        def utc(y, mo, d, h, mi=0):
            return (clock.days_from_civil(y, mo, d) * 86400 + h * 3600 + mi * 60) * 1000
        self.assertEqual(clock.civil_from_days(clock.days_from_civil(2026, 12, 1)), (2026, 12, 1))
        self.assertEqual(clock.local_minutes(utc(2026, 12, 1, 12), se), 13 * 60)
        self.assertEqual(clock.local_minutes(utc(2026, 7, 1, 12), se), 14 * 60)
        self.assertEqual(clock.local_minutes(utc(2026, 3, 29, 0, 59), se), 1 * 60 + 59)   # before the switch
        self.assertEqual(clock.local_minutes(utc(2026, 3, 29, 1, 0), se), 3 * 60)         # 02:00 -> 03:00
        self.assertEqual(clock.local_minutes(utc(2026, 10, 25, 1, 0), se), 2 * 60)        # back to CET
        self.assertEqual(clock.local_minutes(utc(2026, 3, 8, 7, 0), ny), 3 * 60)          # EDT from 2 am
        self.assertEqual(clock.local_minutes(utc(2026, 11, 1, 6, 0), ny), 1 * 60)         # EST from 2 am
        self.assertEqual(clock.local_minutes(utc(2026, 12, 1, 12), {"std": 540, "dst": 540, "rule": "none"}), 21 * 60)
        self.assertEqual([clock.night_level(m) for m in (12 * 60, 21 * 60 + 45, 22 * 60, 3 * 60, 7 * 60 + 15)],
                         [0.0, 0.0, 1.0, 1.0, 0.0])
        self.assertAlmostEqual(clock.night_level(21 * 60 + 52.5), 0.5)
        # chosen hours, over midnight and within one day; start == end means no night
        late = (23 * 60 + 30, 6 * 60)
        self.assertEqual([clock.night_level(m, *late) for m in (22 * 60 + 30, 23 * 60 + 30, 2 * 60, 6 * 60 + 15, 12 * 60)],
                         [0.0, 1.0, 1.0, 0.0, 0.0])
        self.assertAlmostEqual(clock.night_level(6 * 60 + 6, *late), 0.6)
        self.assertEqual([clock.night_level(m, 13 * 60, 14 * 60) for m in (13 * 60 + 30, 15 * 60, 2 * 60)], [1.0, 0.0, 0.0])
        self.assertEqual(clock.night_level(3 * 60, 22 * 60, 22 * 60), 0.0)

    def test_night_mode_settings(self):
        self.login(night=False, tz={"std": 60, "dst": 120, "rule": "eu"},
                   nightStart=23 * 60 + 30, nightEnd=6 * 60, nightBright=10)
        saved = self.saved()
        self.assertEqual((saved["night"], saved["tz"]), (False, {"std": 60, "dst": 120, "rule": "eu"}))
        self.assertEqual(self.m["night_level"](), 0.0)
        self.send({"night": True})                                 # tz and hours kept
        day0 = self.m["clock"].days_from_civil(2026, 12, 1) * 86400
        CLOCK["now"] = day0 + 22 * 3600                            # 23:00 CET: not yet night
        self.assertEqual(self.m["night_level"](), 0.0)
        CLOCK["now"] = day0 + 23 * 3600                            # 00:00 CET
        self.assertEqual(self.m["night_level"](), 1.0)
        self.assertEqual(self.m["local_minutes"](), 0)
        self.assertEqual(self.m["read_state"]()["night"], [1, 23 * 60 + 30, 6 * 60, 10, 1])
        graph = self.m["graph"]
        graph.draw(self.series(120), False, 70, 180, "mmol", None, self.m["night_level"]())
        self.assertEqual(theme.bright(), 10)                        # the chosen night brightness
        for bad in ({"night": "yes"}, {"tz": {"std": 60, "dst": 120, "rule": "mars"}},
                    {"tz": {"std": 9999, "dst": 120, "rule": "eu"}}, {"nightStart": 1440},
                    {"nightEnd": -1}, {"nightBright": 101}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send(bad)


    # ------------------------------------------------------------ critter tricks, calendar, humming
    def walk(self, rows, face=40, friend=False, frames=600):
        """Run one walk of the critter over fixed bar tops; returns every frame's draws and greet."""
        critter = self.m["graph"].critter
        critter.reset()
        seen = []
        for f in range(critter.FIRST_WALK, critter.FIRST_WALK + frames):
            draws, greet = critter.step(f, rows, face, False, friend)
            seen.append((draws, greet))
            if critter._x is None:
                break
        return seen

    def test_critter_jumps_up_a_step_and_sleds_down_a_slope(self):
        critter = self.m["graph"].critter
        rows = [11] * 8 + [5] * 8 + [7, 9, 11, 13] + [13] * 11
        seen = self.walk(rows)
        poses = [d for draws, _ in seen for d in draws if d[3] == "critter"]
        jumps = [d for d in poses if d[2] == critter.SPRITES["jump"]]
        self.assertTrue(jumps)
        self.assertLess(min(d[1] for d in jumps), 5 - 3)          # above the step it lands on
        self.assertTrue(any(d[3] == "sled" for draws, _ in seen for d in draws))

    def test_critter_waves_to_the_face_and_it_winks_back(self):
        graph = self.m["graph"]
        seen = self.walk([9] * 31, face=12)
        greeting = [draws for draws, greet in seen if greet]
        self.assertGreaterEqual(len(greeting), graph.critter.WAVE_F - 1)
        self.assertLessEqual(greeting[0][0][0] + 1 + 3, 12)       # just left of the face
        self.assertTrue(any(d[2] == graph.critter.SPRITES["wave"] for draws in greeting for d in draws))
        self.assertEqual(graph._eyes_state(False, True)[0], "greet")

    def test_friend_comes_from_the_other_side_and_they_meet(self):
        seen = self.walk([9] * 31, friend=True)
        kinds = [{d[3] for d in draws} for draws, _ in seen]
        self.assertIn("friend", kinds[0])
        first = [d for d in seen[0][0] if d[3] == "friend"][0]
        self.assertGreaterEqual(first[0], 28)                     # starts at the right edge
        self.assertTrue(any("heart" in k for k in kinds))
        self.assertFalse(any("friend" in k for k in [{d[3] for d in draws} for draws, _ in self.walk([9] * 31)]))

    def test_a_good_day_yesterday_brings_the_friend(self):
        self.login(tz={"std": 60, "dst": 120, "rule": "eu"})
        clock, graph = self.m["clock"], self.m["graph"]
        midnight = (clock.days_from_civil(2026, 12, 2) * 86400 - 3600) * 1000   # 00:00 CET
        for in_range, expected in ((0.8, True), (0.5, False)):
            with self.subTest(in_range=in_range):
                self.m["days"].clear()
                self.m["counted"] = 0
                day = [(midnight - (288 - i) * 5 * MINUTE, 120 if i < 288 * in_range else 250)
                       for i in range(288)]
                self.m["count_days"](day + [(midnight + 5 * MINUTE, 120)])
                self.assertEqual(graph._friend, expected)

    def at(self, y, mo, d, minutes=12 * 60):
        return self.m["clock"].days_from_civil(y, mo, d), minutes

    def test_snow_in_december_and_a_hat_on_christmas_eve(self):
        graph, extras = self.m["graph"], self.m["graph"].extras
        readings = self.series(120)
        for _ in range(extras.FIRST_SNOW + 200):
            graph.draw(readings, False, 70, 180, "mmol", None, 0.0, self.at(2026, 12, 24))
        self.assertTrue(extras._flakes or extras._caps)
        self.assertIn(graph.RED, micropyxel.frame[:32])           # the hat along the top row
        graph.reset()
        for _ in range(extras.FIRST_SNOW + 200):
            graph.draw(readings, False, 70, 180, "mmol", None, 0.0, self.at(2026, 11, 24))
        self.assertFalse(extras._flakes or extras._caps)
        self.assertNotIn(graph.RED, micropyxel.frame[:32])

    def test_flowers_on_midsummer_eve(self):
        graph = self.m["graph"]
        for date, flowers in (((2027, 6, 25), True), ((2027, 6, 24), False)):   # Friday, Thursday
            graph.reset()
            graph.draw(self.series(120), False, 70, 180, "mmol", None, 0.0, self.at(*date))
            self.assertEqual(graph.PINK in micropyxel.frame[:32], flowers, date)

    def test_fireworks_at_new_year_and_night_mode_steps_aside(self):
        graph = self.m["graph"]
        seen = set()
        for _ in range(100):
            graph.draw(self.series(120), False, 70, 180, "mmol", None, 0.0, self.at(2027, 1, 1, 5))
            seen.update(micropyxel.frame)
        self.assertTrue({graph.MINT, graph.BLUE, graph.PINK} & seen)
        graph.reset()
        graph.draw(self.series(120), False, 70, 180, "mmol", None, 0.0, self.at(2027, 1, 1, 30))
        self.assertNotIn(graph.MINT, micropyxel.frame)
        self.login(tz={"std": 60, "dst": 120, "rule": "eu"})
        CLOCK["now"] = self.m["clock"].days_from_civil(2027, 1, 1) * 86400 - 3600 + 5 * 60   # 00:05 CET
        self.assertEqual(self.m["night_level"](), 0.0)
        CLOCK["now"] += 30 * 60                                   # 00:35: night again
        self.assertEqual(self.m["night_level"](), 1.0)

    CET = {"std": 60, "dst": 120, "rule": "eu"}

    def midnight(self, seconds=0):
        """CLOCK at 00:00 CET on 1 January 2027, plus seconds (negative: before)."""
        CLOCK["now"] = self.m["clock"].days_from_civil(2027, 1, 1) * 86400 - 3600 + seconds

    def test_the_last_ten_seconds_of_the_year_count_down(self):
        self.login(tz=self.CET)
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        graph = self.m["graph"]
        self.midnight(-11)
        self.m["draw"](None)
        self.assertIsNone(newyear.left)                            # 23:59:49: not yet
        self.assertEqual(self.m["night_level"](), 0.0)            # but night mode steps aside
        for left in range(10, 0, -1):
            self.midnight(-left)
            self.m["draw"](None)
            self.assertEqual(newyear.left, left)
            lit = sum(1 for c in micropyxel.frame if c != graph.BG)
            self.assertGreater(lit, 25, left)                     # a digit as tall as the display
            self.assertIn(newyear.EMBER, micropyxel.frame[15 * 32:])   # the fuse
        self.midnight(0)
        self.m["draw"](None)
        self.assertIsNone(newyear.left)
        self.assertEqual(set(micropyxel.frame), {graph.WHITE})    # midnight: a white flash

    def test_the_new_year_fills_the_display_behind_fireworks(self):
        graph, ny = self.m["graph"], newyear
        readings = self.series(120)
        gold = {graph.GRAD + 2 * graph.GRAD_STEPS + k for k in range(5)} | {ny.GOLD}
        seen = set()
        for f in range(200):
            graph.draw(readings, False, 70, 180, "mmol", None, 0.0, self.at(2027, 1, 1, 0))
            if f > ny.INTRO_F + 5:
                seen.update(micropyxel.frame)
        self.assertTrue(gold & seen)                              # the year in gold
        self.assertTrue({graph.PINK, graph.MINT, graph.BLUE, graph.RED} & seen)   # bursts in front
        self.assertEqual(graph.view(), "graph")
        graph.reset()
        graph.draw(readings, False, 70, 180, "mmol", None, 0.0, self.at(2027, 1, 1, ny.YEAR_MIN))
        self.assertFalse(gold - {6} & set(micropyxel.frame))      # then the graph, with rockets over it
        self.assertTrue(ny.rockets(graph._frame, self.at(2027, 1, 1, ny.YEAR_MIN)))

    def test_the_version_matches_the_manifest_and_reaches_the_page(self):
        with open(os.path.join(MPY, "mps.json")) as f:
            self.assertEqual(self.m["VERSION"], json.load(f)["version"])
        self.assertEqual(self.m["read_state"]()["v"], self.m["VERSION"])

    def test_no_tuple_is_sliced_with_a_step(self):
        import re
        for name in os.listdir(MPY):
            if name.endswith(".py"):
                with open(os.path.join(MPY, name)) as f:
                    for n, line in enumerate(f, 1):
                        self.assertIsNone(re.search(r"\[[^\]]*:[^\]]*:[^\]]*\]", line.split("#")[0]),
                                          "%s:%d: MicroPython cannot slice with a step" % (name, n))

    @unittest.skipUnless(shutil.which("micropython"), "needs the MicroPython unix port")
    def test_the_new_year_show_and_tea_timer_run_under_micropython(self):
        import subprocess
        out = subprocess.run(["micropython", os.path.join(HERE, "mp_smoke.py")],
                             capture_output=True, text=True, timeout=120)
        self.assertIn("micropython ok", out.stdout, out.stdout[-500:] + out.stderr[-500:])

    def test_a_fault_in_the_new_year_show_never_stops_the_graph(self):
        graph = self.m["graph"]
        graph._ny = None
        self.addCleanup(setattr, graph, "_ny", None)
        real = newyear.party
        newyear.party = lambda frame, when: 1 / 0
        try:
            graph.draw(self.series(120), False, 70, 180, "mmol", None, 0.0, self.at(2027, 1, 1, 0))
        finally:
            newyear.party = real
        self.assertIs(graph._ny, False)                           # left out from now on ...
        self.assertTrue(set(micropyxel.frame) & set(range(graph.GRAD, graph.PULSE + 1)))   # ... the bars are drawn
        graph.demo(2027)                                          # and the try-out does nothing
        self.assertIs(graph._ny, False)

    def test_new_year_is_not_loaded_on_an_ordinary_day(self):
        graph = self.m["graph"]
        graph._ny = None
        for when in (self.at(2026, 12, 31, 1438), self.at(2027, 1, 1, 20), None):
            graph.draw(self.series(120), False, 70, 180, "mmol", None, 0.0, when)
            graph.set_count(None)
        self.assertIsNone(graph._ny)                              # memory stays free for the rest
        graph.draw(self.series(120), False, 70, 180, "mmol", None, 0.0, self.at(2026, 12, 31, 1439))
        self.assertIs(graph._ny, newyear)

    def test_the_new_year_show_can_be_tried_out_now(self):
        graph, ny = self.m["graph"], newyear
        self.assertEqual(self.m["new_year"]({}, None), {"ok": True})
        self.assertEqual(ny._demo[1], 2027)                    # the year after the mug's date
        shown = []
        for _ in range(ny.DEMO_F + 5):
            self.m["draw"](None)                                  # no values yet: it shows anyway
            shown.append(micropyxel.texts[:1] == [] and sum(1 for c in micropyxel.frame if c) > 20)
        self.assertTrue(all(shown[:ny.COUNT_F + ny.YEAR_F - 1]))
        self.assertIsNone(ny._demo)                            # and then it ends
        self.assertEqual(micropyxel.texts[0][2], "SETUP")

    def test_the_try_out_shows_the_new_year_all_january(self):
        days = self.m["clock"].days_from_civil
        self.login(tz=self.CET)
        for date, year in (((2027, 1, 1), 2027), ((2027, 1, 31), 2027), ((2027, 2, 1), 2028), ((2026, 12, 30), 2027)):
            CLOCK["now"] = days(*date) * 86400 + 12 * 3600
            self.m["new_year"]({}, None)
            self.assertEqual(newyear._demo[1], year, date)
        newyear._demo = None

    def test_the_first_tap_on_new_years_day_shows_the_show_again(self):
        graph, m, gs = self.motion()
        ny = newyear
        self.addCleanup(setattr, graph, "_replayed", None)
        self.addCleanup(setattr, ny, "_demo", None)
        good, low = self.series(120), self.series(60)

        def tap(readings, when, stale=False, night=0.0, frames=8):
            gs.events = gs.EVENT_TAP
            for _ in range(frames):
                graph.draw(readings, stale, 70, 180, "mmol", None, night, when)
            return ny._demo is not None
        noon = self.at(2027, 1, 1, 720)
        self.assertFalse(tap(good, self.at(2027, 1, 2, 720)))     # another day
        self.assertFalse(tap(good, self.at(2027, 1, 1, 359)))     # too early
        self.assertFalse(tap(good, None))
        self.assertFalse(tap(low, noon))                          # the value matters more
        self.assertFalse(tap(good, noon, stale=True))
        self.assertFalse(tap(good, self.at(2027, 1, 1, 400), night=1.0))
        self.assertTrue(tap(good, noon))                          # now
        self.assertEqual(ny._demo[1], 2027)
        self.assertTrue(tap(good, noon))                          # a second knock at once changes nothing
        self.assertTrue(tap(good, noon, frames=ny.COUNT_F + 30))
        self.assertIn(graph._ny.GOLD, micropyxel.frame)
        self.assertFalse(tap(good, noon))                         # a later one ends it
        self.assertEqual(graph.view(), "graph")
        self.assertFalse(tap(good, noon))                         # only once: the tap is a tap again
        self.assertEqual(graph.view(), "tir")
        graph._replayed = None                                    # left alone it ends by itself
        self.assertTrue(tap(good, noon))
        self.frames(good, ny.DEMO_F)
        self.assertIsNone(ny._demo)

    def test_humming_after_an_hour_in_range(self):
        graph, extras = self.m["graph"], self.m["graph"].extras
        for in_range_from, hums in ((60, False), (55, True)):   # index of the first in-range value
            graph.reset()
            readings = [(NOW - (71 - i) * 5 * MINUTE, 120 if i >= in_range_from else 250) for i in range(72)]
            for _ in range(extras.FIRST_TUNE + 30):
                graph.draw(readings, False, 70, 180, "mmol")
            self.assertEqual(extras._tune > 0, hums, in_range_from)

    def test_extras_use_the_graph_palette(self):
        graph, extras = self.m["graph"], self.m["graph"].extras
        self.assertEqual((extras.RED, extras.GREEN, extras.WHITE, extras.AMBER, extras.BLUE, extras.PINK, extras.MINT),
                         (graph.RED, 4, graph.WHITE, graph.AMBER, graph.BLUE, graph.PINK, graph.MINT))
        ny = newyear
        self.assertEqual((ny.RED, ny.GREEN, ny.WHITE, ny.AMBER, ny.BLUE, ny.PINK, ny.MINT, ny.GRAY, ny.LIGHT),
                         (graph.RED, 4, graph.WHITE, graph.AMBER, graph.BLUE, graph.PINK, graph.MINT, graph.GRAY, graph.LIGHT))
        self.assertEqual((ny.GOLD, ny.EMBER), (6, 7))             # the high zone's yellow and its dim brown

    # ------------------------------------------------------------ clock
    def test_time_under_the_large_number(self):
        graph = self.m["graph"]
        readings = self.series(120)
        when = self.at(2026, 12, 2, 14 * 60 + 35)
        self.assertEqual(graph.views.hhmm(when), "14:35")
        graph.draw(readings, False, 70, 180, "mmol", None, 0.0, when)
        graph._view_at = graph._frame - graph.GRAPH_F                # jump to the large number
        graph.draw(readings, False, 70, 180, "mmol", None, 0.0, when)
        self.assertEqual(graph.view(), "big")
        lower = micropyxel.frame[10 * 32:]
        self.assertIn(graph.DIM, lower)                              # the time, small and faint
        self.assertNotIn(graph.WHITE, lower)                         # the number stays above it
        graph.draw(readings, False, 70, 180, "mmol", None, 0.0, None)   # no clock: as before
        self.assertNotIn(graph.DIM, micropyxel.frame)

    def test_night_clock_replaces_the_graph_at_night(self):
        graph = self.m["graph"]
        readings = self.series(120)
        when = self.at(2026, 12, 2, 2 * 60 + 14)
        graph.draw(readings, False, 70, 180, "mmol", None, 1.0, when)
        top, bottom = micropyxel.frame[:10 * 32], micropyxel.frame[11 * 32:]
        self.assertIn(graph.LIGHT, top)                              # 02:14 in large digits
        self.assertIn(4, bottom)                                     # the value, in range green
        self.assertFalse(set(range(graph.GRAD, graph.PULSE)) & set(micropyxel.frame))   # no bars
        graph.draw(readings, True, 70, 180, "mmol", None, 1.0, when)
        self.assertIn(graph.GRAY, micropyxel.frame[11 * 32:])        # stale: grey
        graph.set_night_clock(False)
        graph.draw(readings, False, 70, 180, "mmol", None, 1.0, when)
        self.assertTrue(set(range(graph.GRAD, graph.PULSE)) & set(micropyxel.frame))    # the graph
        graph.set_night_clock(True)
        graph.draw(readings, False, 70, 180, "mmol", None, 0.0, when)   # by day: the graph
        self.assertNotIn(graph.LIGHT, micropyxel.frame[:10 * 32])

    def test_night_clock_setting(self):
        self.login(nightClock=False)
        self.assertEqual(self.m["read_state"]()["night"][4], 0)
        self.assertFalse(self.m["graph"]._night_clock)
        self.send({"nightClock": True})
        self.assertEqual(self.m["read_state"]()["night"][4], 1)
        self.assertTrue(self.m["graph"]._night_clock)
        with self.assertRaises(ValueError):
            self.send({"nightClock": "yes"})

    # ------------------------------------------------------------ Nightscout, LibreLinkUp, backup
    def ns_ok(self, values, step_min=5, newest_age_min=1, status=200):
        """A Nightscout stand-in answering sgv.txt newest first."""
        newest = NOW - newest_age_min * MINUTE

        def handler(url, body):
            if "/api/v1/entries/sgv.txt" not in url:
                return 404, "not found"
            lines = ['"2026-12-02T10:00:00.000Z"\t%d\t%d\t"Flat"\t"xDrip-LibreReceiver"'
                     % (newest - i * step_min * MINUTE, v) for i, v in enumerate(reversed(values))]
            return status, "\n".join(lines) + "\n"
        return handler

    def ns_login(self, **extra):
        person = {"src": "ns", "url": "https://cgm.example.net/", "token": ""}
        person.update(extra)
        return self.send({"people": [person], "unit": "mmol", "low": 70, "high": 180})

    def test_nightscout_reads_the_text_list(self):
        self.ns_login(token="readable-0123456789abcdef")
        requests.handler = self.ns_ok([110, 120, 130])
        self.m["fetch"]()
        url = requests.calls[-1][0]
        self.assertTrue(url.startswith("https://cgm.example.net/api/v1/entries/sgv.txt?count=400"))
        self.assertIn("find%5Bdate%5D%5B%24gte%5D=", url)
        self.assertIn("&token=readable-0123456789abcdef", url)
        feed = self.m["feeds"][0]
        self.assertEqual([v for _, v in feed.readings], [110, 120, 130])
        state = self.m["read_state"]()
        self.assertEqual(state["p"][0][:4], ["n", "cgm.example.net", "ok", 130])
        self.assertNotIn("0123456789abcdef", json.dumps(state))

    def test_nightscout_api_secret_goes_as_sha1(self):
        import hashlib
        self.ns_login(token="my-long-api-secret")
        requests.handler = self.ns_ok([120])
        self.m["fetch"]()
        self.assertNotIn("token=", requests.calls[-1][0])
        self.assertEqual(requests.headers_seen[-1]["api-secret"],
                         hashlib.sha1(b"my-long-api-secret").hexdigest())

    def test_nightscout_one_minute_data_is_thinned_to_five(self):
        self.ns_login()
        requests.handler = self.ns_ok(list(range(100, 460)), step_min=1)   # 6 h of 1-minute values
        self.m["fetch"]()
        got = self.m["feeds"][0].readings
        self.assertTrue(70 <= len(got) <= 73, len(got))
        self.assertEqual(got[-1][1], 459)                         # the newest is kept
        gaps = {got[i + 1][0] - got[i][0] for i in range(len(got) - 1)}
        self.assertEqual(gaps, {5 * MINUTE})

    def test_nightscout_rejected_token_stops_asking(self):
        self.ns_login(token="readable-0123456789abcdef")
        requests.handler = self.ns_ok([120], status=401)
        self.m["fetch"]()
        self.assertEqual(self.m["read_state"]()["p"][0][2], "auth")
        self.assertIsNone(self.m["due"]())

    def test_nightscout_settings_are_checked_and_the_token_kept(self):
        self.ns_login(token="readable-0123456789abcdef")
        self.send({"people": [{"src": "ns", "url": "https://cgm.example.net"}]})   # same site
        person = self.saved()["people"][0]
        self.assertEqual((person["url"], person["token"]), ("https://cgm.example.net", "readable-0123456789abcdef"))
        self.send({"people": [{"src": "ns", "url": "https://other.example.net"}]})     # new site
        self.assertEqual(self.saved()["people"][0]["token"], "")
        for bad in ("cgm.example.net", "https://x.example.net/?token=1", "ftp://x.example.net"):
            with self.subTest(url=bad):
                with self.assertRaises(ValueError):
                    self.send({"people": [{"src": "ns", "url": bad}]})

    def llu(self, password_ok=True, people=1, status=0):
        """A LibreLinkUp stand-in: the first login redirects to the EU region."""
        user_id = "a1b2c3d4-user"
        newest = NOW - 1 * MINUTE

        def ts(ms):
            secs = ms // 1000
            day, rest = divmod(secs, 86400)
            y, mo, d = self.m["clock"].civil_from_days(day)
            h, mi, se = rest // 3600, rest // 60 % 60, rest % 60
            return "%d/%d/%d %d:%02d:%02d %s" % (mo, d, y, (h % 12) or 12, mi, se, "PM" if h >= 12 else "AM")

        def handler(url, body):
            if url.endswith("/llu/auth/login"):
                if url.startswith("https://api.libreview.io"):
                    return 200, {"status": 0, "data": {"redirect": True, "region": "eu"}}
                if not password_ok:
                    return 200, {"status": 2, "error": {"message": "notAuthenticated"}}
                if status:
                    return 200, {"status": status, "data": {"step": {"type": "tou"}}}
                return 200, {"status": 0, "data": {"user": {"id": user_id}, "authTicket": {"token": "tok", "expires": 0}}}
            if url.endswith("/llu/connections"):
                return 200, {"status": 0, "data": [{"patientId": "pat-%d" % i} for i in range(people)]}
            if "/graph" in url:
                graph = [{"FactoryTimestamp": ts(newest - (k * 15 + 15) * MINUTE), "ValueInMgPerDl": 100 + k}
                         for k in range(12)][::-1]
                return 200, {"status": 0, "data": {"graphData": graph, "connection": {"glucoseMeasurement":
                             {"FactoryTimestamp": ts(newest), "ValueInMgPerDl": 140}}}}
            return 404, {}
        return handler, user_id

    def libre_login(self, **extra):
        person = {"src": "libre", "user": "follower@example.com", "pass": "libre-pass"}
        person.update(extra)
        return self.send({"people": [person], "unit": "mmol", "low": 70, "high": 180})

    def test_librelinkup_follows_the_redirect_and_fills_the_history(self):
        import hashlib
        self.libre_login(idx=1)
        requests.handler, user_id = self.llu(people=2)
        self.m["fetch"]()
        urls = [u for u, _ in requests.calls]
        self.assertTrue(urls[1].startswith("https://api-eu.libreview.io/llu/auth/login"))
        self.assertTrue(urls[-1].endswith("/llu/connections/pat-1/graph"))   # the second person
        self.assertEqual(requests.headers_seen[-1]["account-id"], hashlib.sha256(user_id.encode()).hexdigest())
        self.assertEqual(requests.headers_seen[-1]["Authorization"], "Bearer tok")
        got = self.m["feeds"][0].readings
        self.assertEqual(got[-1], (NOW - MINUTE, 140))
        self.assertGreater(len(got), 30)                           # 15-minute history filled in
        self.assertEqual(self.m["read_state"]()["p"][0][2:4], ["ok", 140])
        self.assertNotIn("libre-pass", json.dumps(self.m["read_state"]()))

    def test_librelinkup_wrong_password_and_new_terms_stop_asking(self):
        for kwargs in ({"password_ok": False}, {"status": 4}, {"people": 0}):
            with self.subTest(**kwargs):
                self.libre_login()
                requests.handler, _ = self.llu(**kwargs)
                self.m["fetch"]()
                self.assertEqual(self.m["read_state"]()["p"][0][2], "auth")
                self.assertIsNone(self.m["due"]())

    def test_backup_nightscout_when_the_main_source_fails(self):
        self.send({"people": [{"src": "dexcom", "user": "tester@example.com", "pass": "s3cret-pass",
                               "backup": {"url": "https://cgm.example.net", "token": ""}}],
                   "unit": "mmol", "low": 70, "high": 180})
        ns = self.ns_ok([115, 125])
        requests.handler = lambda url, body: (500, "down") if "dexcom" in url else ns(url, body)
        self.m["fetch"]()
        feed = self.m["feeds"][0]
        self.assertEqual((feed.status, feed.via_backup, feed.readings[-1][1]), ("ok", True, 125))
        self.assertEqual(self.m["read_state"]()["p"][0][5], 2)      # backup in use
        graph = self.m["graph"]
        graph.draw(feed.readings, False, 70, 180, "mmol", 1.0, backup=True)
        self.assertEqual((micropyxel.frame[0], micropyxel.frame[15 * 32]), (graph.AMBER, graph.TRACK_AMBER))   # an amber countdown bar
        dex = dexcom_ok([150])
        requests.handler = lambda url, body: dex(url, body) if "dexcom" in url else ns(url, body)
        self.m["fetch"]()
        self.assertEqual((feed.via_backup, feed.readings[-1][1]), (False, 150))   # back on Dexcom
        requests.handler = lambda url, body: dexcom_wrong_password(url, body) if "dexcom" in url else ns(url, body)
        self.m["fetch"]()
        self.assertEqual((feed.status, feed.via_backup), ("ok", True))     # it has worked: not given up yet
        self.assertEqual(self.m["due"](), None)                    # waits for the next reading ...
        CLOCK["ticks"] += 6 * MINUTE
        self.assertEqual(self.m["due"](), 0)                       # ... then asks the backup again
        calls = len(requests.calls)
        self.m["fetch"]()
        self.assertTrue(all("dexcom" not in u for u, _ in requests.calls[calls:]))   # Dexcom is left alone
        for wait in self.m["feeds_mod"].AUTH_RETRY_MS:             # three more tries, far apart
            CLOCK["ticks"] += wait
            calls = len(requests.calls)
            self.m["fetch"]()
            self.assertEqual(sum("dexcom" in u for u, _ in requests.calls[calls:]), 1)
        self.assertEqual((feed.status, feed.via_backup), ("auth", True))
        CLOCK["ticks"] += 600 * MINUTE
        calls = len(requests.calls)
        self.m["fetch"]()
        self.assertTrue(all("dexcom" not in u for u, _ in requests.calls[calls:]))   # then never Dexcom

    def test_old_settings_file_is_read(self):
        with open("settings.json", "w") as f:
            json.dump({"username": "tester@example.com", "password": "s3cret-pass", "region": "us",
                       "unit": "mgdl", "low": 70, "high": 180}, f)
        value = self.m["load_settings"]()
        self.assertEqual(value["people"], [{"src": "dexcom", "user": "tester@example.com",
                                            "pass": "s3cret-pass", "region": "us"}])

    # ------------------------------------------------------------ two people
    def two(self, **extra):
        values = {"people": [{"src": "dexcom", "user": "tester@example.com", "pass": "s3cret-pass", "name": "t"},
                             {"src": "ns", "url": "https://cgm.example.net", "name": "N"}],
                  "unit": "mmol", "low": 70, "high": 180}
        values.update(extra)
        return self.send(values)

    def test_two_people_are_fetched_separately(self):
        self.two()
        dex, ns = dexcom_ok([150]), self.ns_ok([90, 95])
        requests.handler = lambda url, body: dex(url, body) if "dexcom" in url else ns(url, body)
        self.assertEqual(self.m["due"](), 0)
        self.m["update"](None)
        self.assertEqual(self.m["due"](), 1)
        self.m["update"](None)
        self.assertIsNone(self.m["due"]())
        state = self.m["read_state"]()
        self.assertEqual([p[3] for p in state["p"]], [150, 95])
        self.assertEqual([p[6] for p in state["p"]], ["T", "N"])

    def test_state_stays_small_enough_with_two_people(self):
        self.send({"people": [
            {"src": "libre", "user": "a.rather.long.name@example-mail.com", "pass": "x", "idx": 9, "name": "B",
             "backup": {"url": "https://a-very-long-nightscout-name.herokuapp.com", "token": "readable-0123456789abcdef"}},
            {"src": "dexcom", "user": "another.long.name@example-mail.com", "pass": "y", "name": "W",
             "backup": {"url": "https://another-long-nightscout-name.example.org", "token": "z"}}],
            "unit": "mgdl", "low": 199, "high": 400, "seeThrough": 100, "night": False,
            "nightStart": 1439, "nightEnd": 1439, "nightBright": 100,
            "weather": {"lat": -33.87, "lon": 151.21, "f": True}, "daylight": {}, "steep": 10, "right": 65})
        for feed in self.m["feeds"]:
            feed.status, feed.via_backup = "error", True
            feed.readings = [(NOW - 9999 * MINUTE, 399)]
        state = json.dumps(self.m["read_state"]())
        self.assertLessEqual(len(state), self.m["STATE_MAX"], state)

    def test_the_display_takes_turns_and_stays_on_the_one_who_is_low(self):
        self.two()
        graph = self.m["graph"]
        f0, f1 = self.m["feeds"]
        f0.readings, f1.readings = self.series(120), self.series(130)
        shown = []
        for _ in range(7 * (graph.GRAPH_F + graph.VIEW_F)):
            self.m["draw"](None)
            if not shown or shown[-1] != self.m["shown"]:
                shown.append(self.m["shown"])
        self.assertEqual(shown, [0, 1, 0, 1])                       # a full round of views each
        while graph.view() != "graph":
            self.m["draw"](None)
        self.assertEqual(micropyxel.texts[-1][2], "N" if self.m["shown"] else "T")   # the letter
        f1.readings = self.series(60)                               # the second one goes low
        for _ in range(3 * 2 * (graph.GRAPH_F + graph.VIEW_F)):
            self.m["draw"](None)
            self.assertEqual(self.m["shown"], 1)

    def test_a_switch_does_not_wink(self):
        graph = self.m["graph"]
        high, ok = self.series(200), self.series(120)
        for _ in range(5):
            graph.draw(high, False, 70, 180, "mmol", who=(0, "A"))
        graph.draw(ok, False, 70, 180, "mmol", who=(1, "B"))
        for _ in range(5):
            graph.draw(ok, False, 70, 180, "mmol", who=(1, "B"))
        graph.draw(high, False, 70, 180, "mmol", who=(0, "A"))
        self.assertFalse(graph._frame < graph._wink_until)

    def test_night_clock_shows_both_values(self):
        graph = self.m["graph"]
        when = self.at(2026, 12, 2, 2 * 60 + 14)
        graph.draw(self.series(120), False, 70, 180, "mmol", None, 1.0, when, who=(1, "B"),
                   other=(self.series(60), False))
        bottom = micropyxel.frame[11 * 32:]
        self.assertIn(graph.RED, bottom)                            # the first person, low, on the left
        self.assertIn(4, bottom)                                    # the second, in range
        reds = [i % 32 for i, c in enumerate(bottom) if c == graph.RED]
        greens = [i % 32 for i, c in enumerate(bottom) if c == 4]
        self.assertLess(max(reds), min(greens))

    # ------------------------------------------------------------ forecast
    def test_forecast_continues_the_slope(self):
        graph = self.m["graph"]
        rising = [(NOW - (71 - i) * 5 * MINUTE, 100 + max(0, i - 66) * 10) for i in range(72)]  # +2/min
        self.assertEqual([round(v) for v in graph.forecast.predict(rising)], [170, 190])
        blink = graph.forecast.BLINK_F
        self.frames(rising, graph.SLIDE_F + 2)
        for x, v in ((30, 170), (31, 190)):                          # by turns, one at a time
            self.frames(rising, (blink - graph._frame % blink) % blink)
            if (graph._frame // blink) % 2 != x - 30:
                self.frames(rising, blink)
            column = [micropyxel.frame[y * 32 + x] for y in range(16)]
            self.assertEqual(column.index(graph.LIGHT), graph._row(v))    # its top, light grey
            self.assertEqual(set(column[graph._row(v) + 1:]), {graph.GHOST})   # a faint ghost bar
            self.assertFalse({2, 4, 6} & set(column))                # never a zone's colour
            other = 61 - x
            self.assertFalse({graph.GHOST, graph.LIGHT} & {micropyxel.frame[y * 32 + other] for y in range(16)})
        self.frames(rising, 1, stale=True)
        self.assertEqual({micropyxel.frame[y * 32 + 31] for y in range(16)}, {graph.BG})
        gap = rising[:-3] + [(NOW + 30 * MINUTE, 200)]                # an old gap: no forecast
        self.assertIsNone(graph.forecast.predict(gap))

    # ------------------------------------------------------------ weather
    def weather_ok(self, temp=-3.4, code=71, day=1):
        def handler(url, body):
            if "open-meteo" in url:
                return 200, {"current": {"temperature_2m": temp, "weather_code": code, "is_day": day}}
            return dexcom_ok([120, 125, 130])(url, body)
        return handler

    def test_weather_place_is_rounded_and_can_be_switched_off(self):
        self.login(weather={"lat": 59.306283, "lon": 18.117701})
        self.assertEqual(self.saved()["weather"], {"lat": 59.31, "lon": 18.12, "f": False})
        self.assertEqual(self.m["read_state"]()["w"], 1)
        self.send({"weather": {"f": True}})                     # keeps the place
        self.assertEqual(self.saved()["weather"], {"lat": 59.31, "lon": 18.12, "f": True})
        self.assertEqual(self.m["read_state"]()["w"], 2)
        self.send({"unit": "mgdl"})                             # other settings keep it on
        self.assertEqual(self.m["read_state"]()["w"], 2)
        self.send({"weather": None})
        self.assertNotIn("weather", self.saved())
        self.assertEqual(self.m["read_state"]()["w"], 0)
        for bad in ({"lat": 91, "lon": 0}, {"lat": 0, "lon": "x"}, {"lat": 0, "lon": 0, "f": 1}, "here"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send({"weather": bad})

    def test_weather_is_asked_after_glucose_and_only_the_place_is_sent(self):
        self.login(weather={"lat": 59.31, "lon": 18.12})
        requests.handler = self.weather_ok()
        self.m["update"](None)                                  # glucose first
        self.assertNotIn("open-meteo", requests.calls[-1][0])
        self.m["update"](None)
        url = requests.calls[-1][0]
        self.assertIn("latitude=59.31&longitude=18.12", url)
        self.assertNotIn("tester", url)
        self.assertEqual(requests.headers_seen[-1], {})
        sky = self.m["sky"]
        self.assertEqual((sky.text(), sky.code), ("-3", 71))
        n = len(requests.calls)
        CLOCK["ticks"] += 10 * MINUTE
        self.m["on_connect"](None)                              # never while a phone has just connected
        self.m["update"](None)
        self.m["connected"] = False
        self.assertEqual(len(requests.calls), n)

    def test_weather_view_joins_the_cycle_while_fresh(self):
        self.login(weather={"lat": 59.31, "lon": 18.12})
        requests.handler = self.weather_ok(code=95)
        self.m["update"](None)
        self.m["update"](None)
        graph = self.m["graph"]
        seen = []
        for _ in range(3 * (graph.GRAPH_F + graph.VIEW_F)):
            self.m["draw"](None)
            v = graph.view()
            if not seen or seen[-1] != v:
                seen.append(v)
            if v == "weather":
                drawn = set(micropyxel.frame)
        self.assertEqual(seen, ["graph", "big", "graph", "weather", "graph", "tir"])
        self.assertIn(graph.WHITE, drawn)                       # the temperature
        CLOCK["ticks"] += 4 * 60 * MINUTE                       # no answer for hours: the view leaves
        self.m["connected"] = True
        self.m["draw"](None)
        self.assertIsNone(graph._weather)

    def test_every_kind_of_weather_draws_on_the_display(self):
        import weather
        self.assertEqual([weather.kind(c) for c in (0, 2, 3, 45, 53, 63, 73, 81, 96)],
                         ["sun", "partly", "cloud", "fog", "drizzle", "rain", "snow", "rain", "thunder"])
        self.assertEqual(weather.kind(0, day=False), "moon")
        for what in ("sun", "moon", "partly", "cloud", "fog", "drizzle", "rain", "snow", "thunder"):
            for temp in ("5", "23", "-12", "104"):
                with self.subTest(what=what, temp=temp):
                    for frame in range(0, 40, 3):
                        micropyxel.cls(0)
                        weather.draw(frame, what, temp)
                        self.assertNotEqual(set(micropyxel.frame), {0})
                        self.assertEqual({micropyxel.frame[y * 32] for y in range(16)}, {0})  # column 0 is the countdown's
        w = weather.Weather(0, 0, fahrenheit=True)
        w.temp = -0.4
        self.assertEqual(w.text(), "31")
        w.fahrenheit = False
        self.assertEqual(w.text(), "0")


    # ------------------------------------------------------------ the length of the day
    TZ = {"std": 60, "dst": 120, "rule": "eu"}

    def daylight(self, lat, lon, y, mo, d):
        import sun
        light = sun.Light(lat, lon)
        light.set_day(self.at(y, mo, d)[0])
        return light

    def test_daylight_is_off_until_switched_on_and_shares_the_weathers_place(self):
        self.login(tz=self.TZ)
        self.assertNotIn("daylight", self.saved())
        self.assertIsNone(self.m["light"])
        self.assertEqual(self.m["read_state"]()["w"], 0)
        with self.assertRaises(ValueError):
            self.send({"daylight": {}})                         # no place anywhere
        self.send({"weather": {"lat": 59.306283, "lon": 18.117701}, "daylight": {}})
        self.assertEqual(self.saved()["daylight"], {"lat": 59.31, "lon": 18.12})
        self.assertEqual(self.m["read_state"]()["w"], 1 + 4)
        self.send({"weather": {"lat": -33.87, "lon": 151.21}, "daylight": {}})      # both move
        self.assertEqual(self.saved()["daylight"], {"lat": -33.87, "lon": 151.21})
        self.send({"weather": None, "daylight": {}})            # it needs no weather
        self.assertEqual(self.saved()["daylight"], {"lat": -33.87, "lon": 151.21})
        self.send({"weather": {"f": True}, "daylight": None})   # and the other way round
        self.assertEqual(self.saved()["weather"], {"lat": -33.87, "lon": 151.21, "f": True})
        self.assertNotIn("daylight", self.saved())
        self.assertEqual(self.m["read_state"]()["w"], 2)
        self.send({"daylight": {}})
        self.send({"unit": "mgdl"})                             # other settings keep it on
        self.assertIsNotNone(self.m["light"])
        for bad in ({"lat": 91, "lon": 0}, {"lat": 0}, "here", True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send({"daylight": bad})

    def test_the_length_of_the_day_around_the_world(self):
        for name, lat, lon, date, hours in (("Stockholm", 59.33, 18.07, (2026, 12, 21), 6.08),
                                            ("Stockholm", 59.33, 18.07, (2026, 6, 21), 18.62),
                                            ("Quito", -0.18, -78.47, (2026, 12, 21), 12.12),
                                            ("Sydney", -33.87, 151.21, (2026, 12, 21), 14.41),
                                            ("Tokyo", 35.68, 139.69, (2026, 12, 21), 9.75),
                                            ("Auckland", -36.85, 174.76, (2026, 6, 21), 9.63),
                                            ("Tromso", 69.65, 18.96, (2026, 12, 21), 0),
                                            ("Tromso", 69.65, 18.96, (2026, 6, 21), 24),
                                            ("South Pole", -90, 0, (2026, 12, 21), 24),
                                            ("North Pole", 90, 0, (2026, 12, 21), 0)):
            with self.subTest(place=name, date=date):
                self.assertAlmostEqual(self.daylight(lat, lon, *date).length / 3600, hours, delta=0.03)

    def test_the_change_since_yesterday_and_the_day_the_light_turns(self):
        texts = [self.daylight(59.31, 18.12, 2026, 12, d).change_text() for d in (20, 21, 22, 23)]
        self.assertEqual(texts, ["-0:20", "-0:10", "+0:01", "+0:11"])
        turned = [d for d in range(15, 30) if self.daylight(59.31, 18.12, 2026, 12, d).turned]
        self.assertEqual(turned, [22])
        turned = [d for d in range(15, 30) if self.daylight(-33.87, 151.21, 2026, 6, d).turned]
        self.assertEqual(len(turned), 1)                        # in June in the south
        self.assertEqual(self.daylight(59.31, 18.12, 2026, 3, 20).change_text(), "+5:20")
        self.assertRegex(self.daylight(69.65, 18.96, 2026, 1, 17).change_text(), r"^\+\d+'$")
        self.assertEqual(self.daylight(69.65, 18.96, 2026, 12, 21).length_text(), "0h00")
        self.assertEqual(self.daylight(69.65, 18.96, 2026, 6, 21).length_text(), "24h00")

    def test_the_time_in_range_shows_clock_length_and_change_by_turns(self):
        self.login(tz=self.TZ, night=False, daylight={"lat": 59.31, "lon": 18.12})
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        graph = self.m["graph"]
        self.addCleanup(graph.set_light, None)
        rows, lengths = [], {}
        views = graph.views
        real = views.tir

        def tir(*args):
            rows.append(args[-1])
            real(*args)
        views.tir = tir
        try:
            for _ in range(2 * 340 + 20 + 5):
                self.m["draw"](None)
                lengths[graph.view()] = lengths.get(graph.view(), 0) + 1
        finally:
            views.tir = real
        self.assertEqual(lengths["tir"], 60)                    # 6 s instead of 4
        self.assertEqual(lengths["big"], 40)
        self.assertEqual(rows[:20], [None] * 20)
        self.assertTrue(all(r[0] == rows[20][0] and "h" in r[0] for r in rows[20:40]))
        self.assertTrue(all(r[0][0] in "+-" and ":" in r[0] for r in rows[40:60]))
        self.assertEqual(len(requests.calls), 3)                # nothing but the glucose is asked

    def test_every_daylight_text_fits_beside_the_bar(self):
        graph = self.m["graph"]
        for text in ("6h05", "18h38", "24h00", "+0:01", "-5:20", "+10'", "+47'"):
            for sun in (True, False):
                for who in (None, (1, "N")):
                    with self.subTest(text=text, who=who):
                        micropyxel.cls(0)
                        graph.views.tir([(NOW, 120)], 70, 180, who is not None, (20000, 600), who, (text, 10, sun))
                        lit = [x for y in range(11, 16) for x in range(32) if micropyxel.frame[y * 32 + x] == 10]
                        self.assertGreaterEqual(min(lit), 5 if who else 1)
                        self.assertLessEqual(max(lit), 29)

    # ------------------------------------------------------------ the drink's temperature
    def cup(self, value):
        import temp
        temp.VALUE, temp.reads = value, 0
        self.addCleanup(setattr, temp, "VALUE", 125.0)
        self.addCleanup(self.m["graph"].set_drink, None)
        self.m["start_cup"]()
        return self.m["cup"], temp

    def pour(self, temp, values):
        """Each value is one sensor reading, 5 s apart."""
        for v in values:
            temp.VALUE = v
            CLOCK["ticks"] += 5000
            self.m["cup"].poll()

    def test_firmware_without_the_fix_never_shows_the_drink(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(125.0)
        graph = self.m["graph"]
        seen = set()
        for _ in range(3 * (graph.GRAPH_F + graph.VIEW_F)):
            CLOCK["ticks"] += 100
            self.m["update"](None)
            self.m["draw"](None)
            seen.add(graph.view())
        self.assertGreater(temp.reads, 10)                       # it keeps asking ...
        self.assertIsNone(cup.temp)                              # ... but 125.0 is never a drink
        self.assertEqual(seen, {"graph", "big", "tir"})

    def test_without_the_temp_module_there_is_no_cup(self):
        saved = sys.modules.get("temp")
        sys.modules["temp"] = None                               # import temp fails
        try:
            self.m["start_cup"]()
        finally:
            if saved is None:
                del sys.modules["temp"]
            else:
                sys.modules["temp"] = saved
        self.assertIsNone(self.m["cup"])
        self.m["update"](None)                                   # and nothing breaks

    def test_a_warm_drink_joins_the_cycle_and_leaves_it_when_gone(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(66.0)
        self.assertEqual(temp.unit, temp.CELSIUS)
        self.m["update"](None)
        self.assertTrue(cup.warm)
        graph = self.m["graph"]
        seen = []
        for _ in range(3 * (graph.GRAPH_F + graph.VIEW_F)):
            self.m["draw"](None)
            v = graph.view()
            if not seen or seen[-1] != v:
                seen.append(v)
            if v == "drink":
                drawn = list(micropyxel.frame)
        self.assertEqual(seen, ["graph", "big", "graph", "drink", "graph", "tir"])
        self.assertIn(graph.AMBER, drawn)                        # hot: amber surface and digits
        self.assertIn(graph.LIGHT, drawn)                        # the cup
        self.assertEqual({drawn[y * 32] for y in range(16)} - {graph.LIGHT}, {0})
        self.pour(temp, [29.0, 29.0, 29.0])                      # cooling: stays a while ...
        self.assertTrue(cup.warm)
        self.pour(temp, [27.0, 27.0])                            # ... and leaves below 28
        self.assertFalse(cup.warm)
        self.m["draw"](None)
        self.assertIsNone(graph._drink)

    def test_odd_readings_are_ignored_and_one_spike_is_smoothed(self):
        cup, temp = self.cup(125.0)
        self.pour(temp, [55.0, 56.0, 99.0])                      # one spike: the median stays
        self.assertEqual(cup.temp, 56.0)
        for bad in (125.0, 100.0, -40.0, OSError("adc")):
            with self.subTest(bad=bad):
                self.pour(temp, [55.0, bad])
                self.assertIsNone(cup.temp)
                self.assertFalse(cup.warm)

    def test_the_sensor_is_read_every_five_seconds(self):
        cup, temp = self.cup(60.0)
        for _ in range(51):
            CLOCK["ticks"] += 100                                # 10 fps for 5 s
            cup.poll()
        self.assertEqual(temp.reads, 1 + 1)                      # at once, then after 5 s

    def test_a_drink_that_went_cold_shows_once(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(125.0)
        graph = self.m["graph"]
        for _ in range(20):
            self.m["draw"](None)                                 # past the new value's reset
        self.pour(temp, [45.0, 44.0, 43.0, 42.0, 41.0, 40.4, 39.8, 39.6, 39.3])
        self.m["draw"](None)
        self.assertEqual(graph.view(), "drink")                  # slow cooling: it jumps in
        drawn = set(micropyxel.frame)
        self.assertIn(graph.BLUE, drawn)                         # cold: blue, no steam
        for _ in range(graph.VIEW_F + 5):
            self.m["draw"](None)
        self.pour(temp, [38.0, 37.0])
        self.m["draw"](None)
        self.assertEqual(graph.view(), "graph")                  # only once

    def test_a_hot_drink_shows_once_when_it_is_just_right(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(125.0)
        graph = self.m["graph"]
        for _ in range(20):
            self.m["draw"](None)
        self.pour(temp, [22.0, 40.0, 56.0, 66.0, 72.0, 70.0])    # poured: warming the mug is no news
        self.assertFalse(cup.jump)
        self.pour(temp, [57.0, 56.2, 55.6, 55.2])
        self.m["draw"](None)
        self.assertEqual(graph.view(), "graph")                  # still too hot
        self.pour(temp, [54.9, 54.6, 54.3])
        self.m["draw"](None)
        self.assertEqual(graph.view(), "drink")                  # just right: it jumps in, in mint
        drawn = set(micropyxel.frame)
        self.assertIn(graph.MINT, drawn)
        self.assertNotIn(graph.AMBER, drawn)
        for _ in range(graph.VIEW_F + 5):
            self.m["draw"](None)
        self.pour(temp, [55.2, 54.8, 55.1, 54.0, 53.0])          # wavering round the limit
        self.m["draw"](None)
        self.assertEqual(graph.view(), "graph")                  # only once

    def test_just_right_is_a_setting(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(125.0)
        graph = self.m["graph"]
        self.send({"right": 60, "steep": 4})
        self.assertEqual((self.saved()["right"], cup.right), (60, 60))
        self.assertEqual(self.m["read_state"]()["w"], 128 * 60 + 8 * 4)
        self.send({"unit": "mgdl", "steep": 0})                  # other settings keep it
        self.assertEqual(cup.right, 60)
        self.m["update"](None)
        self.pour(temp, [22.0, 50.0, 66.0, 67.0, 66.0, 65.0, 64.0, 63.0, 62.0, 61.0, 61.0])
        self.assertFalse(cup.take_jump())                        # 61: still too hot
        micropyxel.cls(0)
        cup.draw(0)
        self.assertIn(graph.AMBER, micropyxel.frame)
        self.pour(temp, [60.0, 60.0])
        self.assertTrue(cup.take_jump())                         # 60: now, and in mint
        micropyxel.cls(0)
        cup.draw(0)
        self.assertIn(graph.MINT, micropyxel.frame)
        self.assertNotIn(graph.AMBER, micropyxel.frame)
        for bad in (44, 66, "hot"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send({"right": bad})

    def test_cold_milk_still_gives_just_right(self):
        cup, temp = self.cup(125.0)
        self.pour(temp, [66.0, 66.0, 65.0, 51.0, 51.0])          # a fast fall: not yet
        self.assertFalse(cup.take_jump())
        self.pour(temp, [50.8, 50.6])                            # then steady: now
        self.assertTrue(cup.take_jump())

    def test_a_drink_never_too_hot_gives_no_just_right(self):
        cup, temp = self.cup(125.0)
        self.pour(temp, [30.0, 50.0, 56.0, 56.0, 55.0, 54.5, 54.0, 53.5])
        self.assertFalse(cup.take_jump())

    # ------------------------------------------------------------ the mug has slept (screen off)
    def sleep(self, minutes):
        """The power button: the wall clock moves on, the app's ticks stand still."""
        self.m["update"](None)
        CLOCK["now"] += minutes * 60

    def test_after_a_sleep_a_new_value_is_asked_for_at_once(self):
        feeds = self.m["feeds_mod"]
        self.login()
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        self.sleep(30)
        self.assertGreater(self.m["feeds"][0].next_fetch - CLOCK["ticks"], 4 * MINUTE)  # paused countdown
        calls = len(requests.calls)
        requests.handler = None                                  # Wi-Fi is not back yet
        self.m["update"](None)
        feed = self.m["feeds"][0]
        self.assertTrue(self.m["is_stale"](feed))                # grey from the first frame
        self.assertEqual(len(requests.calls), calls)             # Wi-Fi gets a moment
        self.assertEqual(feed.next_fetch - CLOCK["ticks"], feeds.WAKE_MS)
        for _ in range(feeds.WAKE_TRIES):
            CLOCK["ticks"] = feed.next_fetch
            self.m["update"](None)
            self.assertEqual(feed.next_fetch - CLOCK["ticks"], feeds.START_RETRY_MS)
        CLOCK["ticks"] = feed.next_fetch
        self.m["update"](None)
        self.assertEqual(feed.next_fetch - CLOCK["ticks"], feeds.RETRY_MS[0])   # then the usual back-off
        CLOCK["ticks"] = feed.next_fetch
        requests.handler = dexcom_ok([120, 125, 140], newest_age_min=-30)
        self.m["update"](None)
        self.assertEqual(feed.readings[-1][1], 140)
        self.assertFalse(self.m["is_stale"](feed))
        self.assertEqual(feed.quick, 0)

    def test_a_short_sleep_does_not_ask_too_early(self):
        self.login()
        requests.handler = dexcom_ok([120, 125, 130], newest_age_min=1)
        self.m["update"](None)
        self.sleep(2)
        self.m["update"](None)                                   # the reading is 3 min old: next in 2:20
        self.assertEqual(self.m["feeds"][0].next_fetch - CLOCK["ticks"], 2 * MINUTE + 20000)

    def test_the_first_clock_sync_is_no_sleep(self):
        self.login()
        CLOCK["now"] = 5
        self.m["update"](None)
        before = self.m["feeds"][0].next_fetch
        CLOCK["now"] = NOW / 1000
        self.m["update"](None)
        self.assertEqual(self.m["feeds"][0].next_fetch, before)

    def test_a_sleep_never_retries_a_rejected_login(self):
        self.login()
        requests.handler = dexcom_wrong_password
        self.m["update"](None)
        calls = len(requests.calls)
        self.sleep(60)
        for _ in range(20):
            CLOCK["ticks"] += 10000
            CLOCK["now"] += 10
            self.m["update"](None)
        self.assertEqual(len(requests.calls), calls)

    def test_a_clock_that_is_behind_does_not_make_an_old_value_look_new(self):
        self.login()
        requests.handler = dexcom_ok([120], newest_age_min=-30)  # the mug's clock is 30 min behind
        self.m["update"](None)
        self.assertFalse(self.m["is_stale"](self.m["feeds"][0]))
        CLOCK["now"] += 17 * 60
        CLOCK["ticks"] += 17 * MINUTE
        self.assertTrue(self.m["is_stale"](self.m["feeds"][0]))

    def test_old_weather_and_an_old_drink_do_not_survive_a_sleep(self):
        import weather
        self.login()
        self.send({"weather": {"lat": 59.31, "lon": 18.12, "f": False}})
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        sky = self.m["sky"]
        sky.temp, sky.code = -3.0, 71
        sky.got_at, sky.next_fetch = CLOCK["ticks"], CLOCK["ticks"] + 30 * MINUTE
        cup, temp = self.cup(66.0)
        self.pour(temp, [66.0, 66.0])
        temp.VALUE = 30.0                                        # it cooled while the mug slept
        self.sleep(4 * 60)
        self.m["update"](None)
        self.assertFalse(sky.fresh())
        self.assertEqual(sky.next_fetch - CLOCK["ticks"], weather.WAKE_MS)
        self.assertEqual(cup.temp, 30.0)
        self.assertFalse(cup.take_jump())                        # no news about a drink from before

    def test_a_cold_drink_shows_with_a_sensor_that_gives_whole_degrees(self):
        cup, temp = self.cup(125.0)
        self.pour(temp, [45.0, 44.0, 44.0, 43.0, 42.0, 42.0, 41.0, 41.0, 40.0, 40.0, 40.0])
        self.assertFalse(cup.take_jump())
        self.pour(temp, [39.0, 39.0])
        self.assertTrue(cup.take_jump())

    def test_a_poured_out_drink_does_not_count_as_cold(self):
        cup, temp = self.cup(125.0)
        self.pour(temp, [62.0, 61.0, 60.0, 24.0, 23.0, 23.0])   # emptied: a fast fall
        self.assertFalse(cup.take_jump())
        self.assertFalse(cup.warm)

    def test_the_drink_follows_the_weather_unit(self):
        cup, temp = self.cup(60.0)
        self.login()
        cup.poll()
        self.assertEqual(cup.text(), "60")
        self.send({"weather": {"lat": 59.31, "lon": 18.12, "f": True}})
        self.assertEqual(cup.text(), "140")

    def test_taps_go_through_the_drink_too(self):
        graph, m, gs = self.motion()
        readings = self.series(120)
        self.frames(readings, 20)
        graph.set_drink(self)                                    # stands in for a warm drink
        self.addCleanup(graph.set_drink, None)
        seen = []
        for _ in range(4):
            gs.events = gs.EVENT_TAP
            self.frames(readings, 6)
            seen.append(graph.view())
        self.assertEqual(seen, ["drink", "tir", "drink", "tir"])
        graph.set_weather(self)
        self.addCleanup(graph.set_weather, None)
        self.frames(readings, graph.VIEW_F + 1)                  # back on the graph
        graph._tapped = None
        seen = []
        for _ in range(3):
            gs.events = gs.EVENT_TAP
            self.frames(readings, 6)
            seen.append(graph.view())
        self.assertEqual(seen, ["drink", "weather", "tir"])

    def ring(self):
        """How many of the display's edge pixels are mint (the tea timer's ring)."""
        graph = self.m["graph"]
        edge = {(x, 0) for x in range(32)} | {(x, 15) for x in range(32)} | {(0, y) for y in range(16)} | {(31, y) for y in range(16)}
        return sum(1 for x, y in edge if micropyxel.frame[y * 32 + x] == graph.MINT)

    def test_the_tea_timer_is_off_until_switched_on(self):
        self.login()
        self.assertNotIn("steep", self.saved())
        self.assertIsNone(self.m["tea"])
        self.send({"steep": 4})
        self.assertEqual(self.saved()["steep"], 4)
        self.assertEqual(self.m["read_state"]()["w"], 4 * 8)
        self.send({"unit": "mgdl"})                               # other settings keep it on
        self.assertEqual(self.m["tea"].ms, 4 * 60000)
        self.send({"steep": 0})
        self.assertNotIn("steep", self.saved())
        self.assertIsNone(self.m["tea"])
        for bad in (11, -1, "four"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.send({"steep": bad})

    def test_the_tea_timer_fills_a_ring_from_the_pour(self):
        self.login(steep=4)
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(21.0)
        graph, tea = self.m["graph"], self.m["tea"]
        self.pour(temp, [21.0, 21.0, 21.0])
        for _ in range(20):
            self.m["draw"](None)
        self.assertFalse(tea.running())
        self.pour(temp, [80.0, 80.0])                             # boiling water poured in
        self.m["draw"](None)
        self.assertTrue(tea.running())
        self.assertEqual(graph.view(), "drink")                   # it shows the time left at once
        self.assertEqual(tea.left(), "4:00")
        CLOCK["ticks"] += 2 * 60000 - 5000                         # half-way
        self.m["draw"](None)
        self.assertTrue(40 <= self.ring() <= 50, self.ring())
        CLOCK["ticks"] += 2 * 60000 + 5000
        self.m["draw"](None)                                      # ready: the ring blinks ...
        self.assertFalse(tea.running())
        blinks = 0
        for _ in range(30):
            self.m["draw"](None)
            blinks += self.ring() > 80
        self.assertTrue(0 < blinks < 20)                          # ... for a while, by turns
        self.assertEqual(graph.view(), "drink")                   # and the drink comes up
        self.assertEqual(self.ring(), 0)

    def test_the_tea_timer_needs_a_pour_and_stops_when_poured_out(self):
        self.login(steep=3)
        requests.handler = dexcom_ok([120, 125, 130])
        self.m["update"](None)
        cup, temp = self.cup(70.0)                                # a drink already in the mug at start
        tea = self.m["tea"]
        self.pour(temp, [70.0, 70.0])
        self.m["draw"](None)
        self.assertFalse(tea.running())
        self.pour(temp, [20.0, 20.0, 20.0, 75.0, 75.0])           # emptied, then filled again
        self.m["draw"](None)
        self.assertTrue(tea.running())
        self.pour(temp, [20.0, 20.0, 20.0])                       # poured out
        self.m["draw"](None)
        self.assertFalse(tea.running())
        self.pour(temp, [75.0, 75.0])
        self.m["draw"](None)
        self.assertTrue(tea.running())
        self.m["mark"] = (NOW - 10 * MINUTE, CLOCK["ticks"])      # the mug slept
        self.m["woke"]()
        self.assertFalse(tea.running())

    def test_every_drink_temperature_draws(self):
        import drink
        for t in (31.0, 45.0, 59.9, 60.0, 85.0):
            for frame in range(0, 30, 4):
                with self.subTest(t=t, frame=frame):
                    micropyxel.cls(0)
                    drink.draw(frame, t, str(int(t)), "14:35" if frame % 8 else None)
                    self.assertEqual({micropyxel.frame[y * 32] for y in range(16)}, {0})
        self.assertEqual([drink.zone(t) for t in (35, 40, 55, 56)], ["cold", "warm", "warm", "hot"])


if __name__ == "__main__":
    unittest.main()
