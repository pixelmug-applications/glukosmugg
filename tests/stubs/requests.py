# Stand-in for the mug's requests module. Tests set `handler(url, body)` to return
# (status_code, text); every call is recorded in `calls`. Nothing goes on the network.
import json as _json

calls = []
headers_seen = []
handler = None
date = None         # a function giving the server's time as a Date header, which answers then carry


class Response:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text
        if date is not None:
            self.headers = {"Date": date()}

    def close(self):
        pass


def get(url, headers=None, timeout=None):
    return post(url, None, None, headers, timeout)


def post(url, json=None, data=None, headers=None, timeout=None):
    body = json if json is not None else data
    calls.append((url, body))
    headers_seen.append(dict(headers or {}))
    if handler is None:
        raise OSError("no network in tests")
    status, text = handler(url, body)
    return Response(status, text if isinstance(text, str) else _json.dumps(text))
