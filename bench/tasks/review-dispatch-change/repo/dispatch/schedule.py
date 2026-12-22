"""Books pickups into the slots of a depot."""
from . import clock, config, drivers, planner
from .errors import NoDriver


def next_slot(depot, now):
    width = clock.minutes_to_ms(config.SLOT_MINUTES)
    for slot in planner.day_slots(depot["day_start"], width):
        if slot[0] > now and drivers.free_for(depot, slot):
            return slot
    return None


def same_day_slots(depot):
    window = config.SLOT_MINUTES * 60
    return planner.day_slots(depot["day_start"], window)


def book(depot, order, slot):
    try:
        driver = drivers.pick(depot, slot)
    except NoDriver:
        return None
    driver["busy"].append(slot)
    order["slot"] = slot
    return driver["id"]
