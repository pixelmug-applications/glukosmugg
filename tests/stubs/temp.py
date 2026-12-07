"""Stand-in for the mug firmware's temp module (water temperature). Tests set VALUE by hand;
125.0 is what firmware up to December 2026 always returns (the wrong ADC pin)."""

CELSIUS, FAHRENHEIT = 0, 1
TRIP_HIGH, TRIP_LOW = 0, 1
VALUE = 125.0
unit = CELSIUS
reads = 0


def set_unit(u):
    global unit
    unit = u


def get_unit():
    return unit


def read():
    global reads
    reads += 1
    if isinstance(VALUE, Exception):
        raise VALUE
    return VALUE
