"""The one clock of the program. Everything here counts in whole milliseconds, but `source` and `sleeper`."""
import math
import time
from fractions import Fraction

source = time.time  # tests put their own here
sleeper = time.sleep


def ms(seconds):
    """Whole milliseconds of a number of seconds, as it is written, half up."""
    return nearest(Fraction(repr(seconds)) * 1000)


def nearest(number):
    return math.floor(Fraction(number) + Fraction(1, 2))


def now():
    return ms(source())


def sleep(duration):
    if duration > 0:
        sleeper(duration / 1000)
