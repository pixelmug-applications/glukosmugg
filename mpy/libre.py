# libre.py — reads glucose from LibreLinkUp, Abbott's app for people who follow a FreeStyle
# Libre user (Libre 2 and 3). Like Dexcom Share it is an unofficial client of the follower app's
# service, so Abbott can change it at any time.
#
#   POST /llu/auth/login          -> a token and the user id (or a redirect to the user's region)
#   GET  /llu/connections         -> the people this account follows; we take number idx
#   GET  /llu/connections/<id>/graph -> the last 12 hours (every 15 min) and the newest reading
#
# Every call after the login carries the token and account-id = SHA-256 of the user id.
# The 15-minute history is filled in to a 5-minute grid (cgm.grid) so it draws like the others.

import json

import requests

import cgm
import clock

BASE = "https://api.libreview.io"
HEADERS = {"Content-Type": "application/json", "Accept": "application/json",
           "product": "llu.android", "version": "4.16.0", "Cache-Control": "no-cache"}
TIMEOUT = 10


def parse_ts(text):
    """'12/2/2026 9:15:00 AM' (FactoryTimestamp, UTC) -> epoch ms, or None."""
    try:
        date, hms, ampm = text.split(" ")
        mo, d, y = date.split("/")
        h, mi, s = hms.split(":")
        h = int(h) % 12 + (12 if ampm.upper() == "PM" else 0)
        day = clock.days_from_civil(int(y), int(mo), int(d))
        return (day * 86400 + h * 3600 + int(mi) * 60 + int(s)) * 1000
    except (ValueError, AttributeError):
        return None


def _point(item):
    if not isinstance(item, dict):
        return None
    t = parse_ts(item.get("FactoryTimestamp") or "")
    v = item.get("ValueInMgPerDl")
    if t is None or not isinstance(v, (int, float)) or v <= 0:
        return None
    return t, v


class LibreLinkUp:
    def __init__(self, username, password, idx=0):
        self.username = username
        self.password = password
        self.idx = idx
        self.base = BASE
        self.token = None
        self.account = None
        self.patient = None

    def _call(self, path, body=None):
        headers = dict(HEADERS)
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
            headers["account-id"] = self.account
        response = None
        try:
            if body is None:
                response = requests.get(self.base + path, headers=headers, timeout=TIMEOUT)
            else:
                response = requests.post(self.base + path, json=body, headers=headers, timeout=TIMEOUT)
            code, text = response.status_code, response.text
            cgm.heard(response)
        finally:
            if response is not None:
                response.close()
        if code == 401 and self.token:
            self.token = None                      # the session ran out: log in again next time
            raise cgm.CgmError("session expired")
        if code != 200:
            raise cgm.CgmError("HTTP %d" % code)
        return json.loads(text)

    def login(self):
        self.token = None
        for _ in range(2):                         # at most one redirect to the user's region
            answer = self._call("/llu/auth/login", {"email": self.username, "password": self.password})
            status = answer.get("status")
            data = answer.get("data") or {}
            if data.get("redirect") and data.get("region"):
                self.base = "https://api-%s.libreview.io" % data["region"]
                continue
            if status == 2:
                raise cgm.AuthError("wrong e-mail or password")
            if status == 4:
                raise cgm.AuthError("accept the new terms in the LibreLinkUp app")
            user = data.get("user") or {}
            ticket = data.get("authTicket") or {}
            if status != 0 or not user.get("id") or not ticket.get("token"):
                raise cgm.CgmError("login failed (status %s)" % status)
            self.account = cgm.hexdigest("sha256", user["id"])
            self.token = ticket["token"]
            return
        raise cgm.CgmError("too many redirects")

    def readings(self, now=None):
        """[(epoch_ms, mg_dl), ...] oldest first, on a 5-minute grid over the last 6 hours."""
        had = self.token is not None
        try:
            return self._readings()
        except cgm.AuthError:
            raise
        except cgm.CgmError:
            if not had or self.token is not None:
                raise
            return self._readings()                # the session ran out: log in once more

    def _readings(self):
        if not self.token:
            self.login()
        if self.patient is None:
            people = self._call("/llu/connections").get("data") or []
            if self.idx >= len(people):
                raise cgm.AuthError("this account follows %d people" % len(people))
            self.patient = people[self.idx].get("patientId")
        data = self._call("/llu/connections/%s/graph" % self.patient).get("data") or {}
        points = []
        for item in data.get("graphData") or []:
            p = _point(item)
            if p is not None:
                points.append(p)
        p = _point((data.get("connection") or {}).get("glucoseMeasurement"))
        if p is not None:
            points.append(p)
        return cgm.grid(points)
