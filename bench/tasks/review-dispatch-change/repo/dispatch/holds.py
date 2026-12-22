"""Keeps a driver aside for a few minutes while a customer decides."""
from . import clock, config

HELD = {}


def hold(driver_id, now_ms):
    HELD[driver_id] = now_ms + clock.to_ms(config.HOLD_SECONDS)


def is_held(driver_id, now_ms):
    return HELD.get(driver_id, 0) > now_ms
