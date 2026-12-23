# dexcom.py — Dexcom Share follower client for MicroPython on the PixelMug S1.
#
# Same two-step login as the Android app and the computer bot:
#   AuthenticatePublisherAccount -> LoginPublisherAccountById -> ReadPublisherLatestGlucoseValues
# The session id is kept in memory. Only an answer that says no (an expired session) leads to a new
# login; when no answer comes at all (Wi-Fi, a timeout) the session is still good and is kept, so
# the next try is one short call instead of three. An empty list where there were readings can also
# mean a session that another app has pushed out: then too the mug logs in again, once.

import json

import requests

import cgm

APPLICATION_ID = "d89443d2-327c-4a6f-89e5-496bbb0317db"
REGIONS = {
    "eu": "https://shareous1.dexcom.com/ShareWebServices/Services",
    "us": "https://share2.dexcom.com/ShareWebServices/Services",
}
HEADERS = {"Content-Type": "application/json", "Accept": "application/json"}
TIMEOUT = 10          # seconds; the display stands still while the mug waits


class DexcomError(Exception):
    auth = False


class AuthError(DexcomError):
    """Wrong username/password: do not retry until the settings change (Dexcom locks accounts)."""
    auth = True


AUTH_CODES = ("AccountPasswordInvalid", "PasswordInvalid", "AccountNotFound", "NotFound",
              "SSO_Authenticate", "InvalidArgument")


def _post(url, body):
    """POST and return the response text; raise on a non-200 answer."""
    response = None
    try:
        if body is None:
            response = requests.post(url, data=b"", headers=HEADERS, timeout=TIMEOUT)
        else:
            response = requests.post(url, json=body, headers=HEADERS, timeout=TIMEOUT)
        text = response.text
        cgm.heard(response)
        if response.status_code != 200:
            raise DexcomError("HTTP %d %s" % (response.status_code, text[:80]))
        return text
    finally:
        if response is not None:
            response.close()


def _unquote(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1]
    return text


def parse_wt(wt):
    """'Date(1732990000000)' or '/Date(1732990000000+0100)/' -> epoch ms, or None."""
    if not wt:
        return None
    i = wt.find("Date(")
    if i < 0:
        return None
    i += 5
    j = i
    while j < len(wt) and "0" <= wt[j] <= "9":
        j += 1
    if j == i:
        return None
    return int(wt[i:j])


class DexcomShare:
    def __init__(self, username, password, region="eu"):
        self.username = username
        self.password = password
        self.base = REGIONS.get(region, REGIONS["eu"])
        self.account = None     # Dexcom's id for the login; it never changes
        self.session = None
        self.empty = False      # the last answer held no readings

    def login(self):
        self.session = None
        try:
            if self.account is None:
                self.account = _unquote(_post(self.base + "/General/AuthenticatePublisherAccount", {
                    "accountName": self.username,
                    "password": self.password,
                    "applicationId": APPLICATION_ID,
                }))
            session = _unquote(_post(self.base + "/General/LoginPublisherAccountById", {
                "accountId": self.account,
                "password": self.password,
                "applicationId": APPLICATION_ID,
            }))
        except DexcomError as error:
            self.account = None
            text = str(error)
            for code in AUTH_CODES:
                if code in text:
                    raise AuthError("wrong username or password")
            raise
        if not session or session.startswith("00000000"):
            self.account = None
            raise AuthError("login rejected")
        self.session = session

    def _read(self, minutes, count):
        url = "%s/Publisher/ReadPublisherLatestGlucoseValues?sessionId=%s&minutes=%d&maxCount=%d" % (
            self.base, self.session, minutes, count)
        return json.loads(_post(url, None))

    def readings(self, now=None, minutes=360, count=72):
        """[(epoch_ms, mg_dl), ...] oldest first. Readings without a time are skipped."""
        old = self.session is not None
        if not old:
            self.login()
        try:
            raw = self._read(minutes, count)
        except DexcomError:
            if not old:
                self.session = None
                raise
            raw = None                          # the session has run out
        if old and (raw is None or (not raw and not self.empty)):
            self.login()
            raw = self._read(minutes, count)
        self.empty = not raw
        out = []
        for item in raw or []:
            value = item.get("Value")
            ts = parse_wt(item.get("WT")) or parse_wt(item.get("ST"))
            if ts is None or not isinstance(value, (int, float)) or value <= 0:
                continue
            out.append((ts, value))
        out.sort()
        return out
