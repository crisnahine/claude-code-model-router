"""The one clock of the program. Everything but `source` and `sleeper` is in whole milliseconds."""
import math
import time

source = time.time  # tests put their own here
sleeper = time.sleep


def whole(value):
    """The nearest whole number, half up."""
    return math.floor(value + 0.5)


def from_seconds(seconds):
    return whole(seconds * 1000)


def now():
    return from_seconds(source())


def sleep(duration):
    if duration > 0:
        sleeper(duration / 1000)
