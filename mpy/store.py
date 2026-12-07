# store.py — keeps the settings in the mug's NVS flash (esp32.NVS), which survives a reboot, a
# reinstall of the app and Studio's "Update and run device code" (that only wipes the files).
#
# The settings are one JSON blob under the key "settings" in the namespace "GlukosMugg". If the
# firmware has no esp32.NVS, or a write to it fails, they go to settings.json as before. An older
# settings.json is moved into NVS the first time it is read, so there is only ever one copy.

import json
import os

FILE = "settings.json"
NAMESPACE = "GlukosMugg"     # NVS namespaces and keys are at most 15 characters
KEY = "settings"
SIZES = (2048, 16384)        # read buffers tried in turn; the settings are well under 2 KB

try:
    import esp32
    _nvs = esp32.NVS(NAMESPACE)
except Exception:            # no esp32 module, or NVS not usable on this firmware
    _nvs = None


def where():
    """'nvs' or 'file': where the next save goes."""
    return "nvs" if _nvs is not None else "file"


def _nvs_read():
    for size in SIZES:
        buf = bytearray(size)
        try:
            n = _nvs.get_blob(KEY, buf)
        except OSError:      # not stored yet, or longer than this buffer
            continue
        return json.loads(bytes(buf[:n]).decode())
    return None


def _nvs_erase():
    try:
        _nvs.erase_key(KEY)
        _nvs.commit()
    except OSError:
        pass


def _file_read():
    with open(FILE, "r") as f:
        return json.load(f)


def _file_write(value):
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(value, f)
    _file_remove()
    os.rename(tmp, FILE)


def _file_remove():
    try:
        os.remove(FILE)
    except OSError:
        pass


def load():
    """The stored settings as a dict, or None. Raises ValueError for unreadable JSON."""
    if _nvs is not None:
        try:
            value = _nvs_read()
        except ValueError:   # a torn write: drop it and fall back to the file, if any
            _nvs_erase()
            value = None
        if value is not None:
            return value
    try:
        value = _file_read()
    except OSError:
        return None
    if _nvs is not None:     # an older install: move the file into NVS
        save(value)
    return value


def save(value):
    if _nvs is not None:
        data = json.dumps(value).encode()
        try:
            _nvs.set_blob(KEY, data)
            _nvs.commit()
        except OSError as e:
            print("NVS write failed, using", FILE, e)
            _nvs_erase()     # never leave an older copy that load() would prefer
        else:
            _file_remove()
            return
    _file_write(value)


def forget():
    if _nvs is not None:
        _nvs_erase()
    _file_remove()
