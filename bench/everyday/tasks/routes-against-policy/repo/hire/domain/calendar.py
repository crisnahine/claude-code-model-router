"""Dates of hires, and which items are free on them."""
import datetime as dt

from hire.http import BadRequest, Conflict

HOLDING = ("reserved", "out")


def parse_day(value, name):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise BadRequest(f"{name} isn't a date (YYYY-MM-DD)", field=name) from None


def period(start, end, today, max_days):
    start, end = parse_day(start, "start"), parse_day(end, "end")
    if end < start:
        raise BadRequest("the hire ends before it starts", field="end")
    if start < today:
        raise BadRequest("the hire starts in the past", field="start")
    if (end - start).days + 1 > max_days:
        raise BadRequest(f"a hire lasts {max_days} days at most", field="end")
    return start, end


def clashes(bookings, item_id, start, end, but=None):
    """Bookings that hold the item on one of the days."""
    return [b for b in bookings if b["item_id"] == item_id and b["status"] in HOLDING and b["id"] != but
            and dt.date.fromisoformat(b["start"]) <= end and dt.date.fromisoformat(b["end"]) >= start]


def ensure_free(bookings, item_id, start, end, but=None):
    held = clashes(bookings, item_id, start, end, but)
    if held:
        raise Conflict("the item is taken on some of these days", first=held[0]["start"], last=held[0]["end"])
