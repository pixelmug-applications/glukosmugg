"""Stand-in for MicroPython's esp32 module: only NVS, kept in FLASH so it outlives a "reinstall"
(a fresh load of the mug code). Errors are raised as OSError, as on the mug."""

FLASH = {}          # (namespace, key) -> bytes; tests clear it in setUp
FAIL_WRITES = False  # set to True to make set_blob fail like a full NVS partition


class NVS:
    def __init__(self, namespace):
        if len(namespace) > 15:
            raise ValueError("namespace too long")
        self.ns = namespace

    def set_blob(self, key, value):
        if len(key) > 15:
            raise ValueError("key too long")
        if FAIL_WRITES:
            raise OSError(-4363)        # ESP_ERR_NVS_NOT_ENOUGH_SPACE
        FLASH[(self.ns, key)] = bytes(value)

    def get_blob(self, key, buf):
        data = FLASH.get((self.ns, key))
        if data is None:
            raise OSError(-4354)        # ESP_ERR_NVS_NOT_FOUND
        if len(data) > len(buf):
            raise OSError(-4364)        # ESP_ERR_NVS_INVALID_LENGTH
        buf[:len(data)] = data
        return len(data)

    def erase_key(self, key):
        if FLASH.pop((self.ns, key), None) is None:
            raise OSError(-4354)

    def commit(self):
        pass
