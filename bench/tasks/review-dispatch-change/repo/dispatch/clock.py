"""Time helpers. Every stored time is epoch milliseconds."""
import time


def now_ms():
    return int(time.time() * 1000)


def to_ms(seconds):
    return int(seconds * 1000)


def minutes_to_ms(minutes):
    return to_ms(minutes * 60)
