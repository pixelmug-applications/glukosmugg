# Stand-in for the mug's g_sensor: tests set accel and events by hand.
STATUS_IDE, STATUS_INIT_RUNNING, STATUS_OK = 0, 1, 2
EVENT_TAP = 0x0100
accel = [0.0, 0.0, 1.0]     # upright: +1 g on Z
events = 0
status = STATUS_OK


def init():
    return True


def is_ready():
    return status


def deinit():
    pass


def get_accel():
    if status != STATUS_OK:
        raise RuntimeError("no snapshot")
    return tuple(accel)


def poll_events():
    global events
    out, events = events, 0
    return out
