"""Delivery slots: which are free, and who gets the last place in one."""
import datetime as dt
from typing import Dict, List, Optional

from pellworth.delivery.models import Slot
from pellworth.infra import db
from pellworth.infra.caches import SLOTS
from pellworth.infra.settings import MINUTE, SLOT_HOLD_SECONDS

AREAS_PER_VAN = 3


def slots_on(day: dt.date) -> List[Slot]:
    rows = db.query("SELECT code, day, hour, area, capacity, booked FROM slots WHERE day = %s ORDER BY code", day)
    return [Slot(**row) for row in rows]


def free_hours(day: dt.date, area: str) -> List[int]:
    """The hours that still have room, for the calendar in the checkout."""
    key = f"hours:{day}:{area}"
    hours = SLOTS.get(key)
    if hours is None:
        hours = sorted(slot.hour for slot in slots_on(day) if slot.area == area and slot.free)
        SLOTS.set(key, hours, ttl=MINUTE)
    return hours


def full_areas(day: dt.date) -> List[str]:
    """Areas without a single free slot, for the notice on the first page."""
    full = SLOTS.get(f"full:{day}")
    if full is None:
        slots = slots_on(day)
        full = {slot.area for slot in slots} - {slot.area for slot in slots if slot.free}
        SLOTS.set(f"full:{day}", full, ttl=5 * MINUTE)
    return sorted(full)


def reserve(code: str, basket_id: str) -> bool:
    """Take a place in a slot. Two people can press the button at the same moment, so one of them has to wait."""
    with SLOTS.lock(f"reserve:{code}", SLOT_HOLD_SECONDS):
        row = db.one("SELECT capacity - booked AS free FROM slots WHERE code = %s", code)
        if row is None or row["free"] < 1:
            return False
        db.execute("UPDATE slots SET booked = booked + 1 WHERE code = %s", code)
        SLOTS.set(f"held:{code}:{basket_id}", int(dt.datetime.now().timestamp()), ttl=20 * MINUTE)
    return True


def held_by(basket_id: str) -> Optional[str]:
    """The slot that a basket holds a place in."""
    for key in SLOTS.keys(f"held:*:{basket_id}"):
        return key.split(":")[1]
    return None


def add_up(day: dt.date) -> Dict[str, int]:
    """Free places by area. Runs on one server at a time, and the others skip it."""
    with SLOTS.lock(f"add-up:{day}", blocking=False) as mine:
        if not mine:
            return {}
        totals: Dict[str, int] = {}
        for slot in slots_on(day):
            totals[slot.area] = totals.get(slot.area, 0) + slot.free
        return totals


def needs_warming(day: dt.date) -> bool:
    """Whether nobody has asked for this day yet, so that the first visitor would wait for every area."""
    return not SLOTS.keys(f"hours:{day}:*")
