"""Bookings of rooms (docs/bookings.md)."""
import dataclasses
import datetime as dt
from typing import Optional

from alderwick import clock, config, opening_hours, rooms
from alderwick.db import transaction
from alderwick.errors import BadRequest, Conflict, Forbidden, NotFound

QUARTER = dt.timedelta(minutes=15)


@dataclasses.dataclass(frozen=True)
class Booking:
    id: int
    room_id: int
    member_id: int
    starts_at: dt.datetime
    ends_at: dt.datetime
    cancelled: Optional[str]


def _booking(row):
    return Booking(
        row["id"],
        row["room_id"],
        row["member_id"],
        clock.parse(row["starts_at"]),
        clock.parse(row["ends_at"]),
        row["cancelled"],
    )


def _check_time(starts_at, ends_at):
    for moment in (starts_at, ends_at):
        if moment.minute % 15 or moment.second:
            raise BadRequest("a booking starts and ends on a quarter of an hour")
    if starts_at.date() != ends_at.date() or not QUARTER <= ends_at - starts_at <= dt.timedelta(hours=8):
        raise BadRequest("a booking takes 15 minutes to 8 hours of one day")
    if starts_at < clock.now():
        raise BadRequest("that time is over")
    if starts_at > clock.in_days(config.BOOK_AHEAD_DAYS):
        raise BadRequest(f"rooms can be booked {config.BOOK_AHEAD_DAYS} days ahead")
    if not opening_hours.is_open(starts_at, ends_at):
        raise BadRequest("the house is closed at that time")


def to_come(conn, member_id):
    """A member's bookings that haven't begun, the next one first."""
    rows = conn.execute(
        "SELECT * FROM bookings WHERE member_id = ? AND starts_at > ? AND cancelled IS NULL ORDER BY starts_at, id",
        (member_id, clock.text()),
    )
    return [_booking(row) for row in rows]


def book(conn, member, room_id, starts_at, ends_at):
    """Books a room for a member. Opens a transaction."""
    _check_time(starts_at, ends_at)
    room = rooms.load(conn, room_id)
    with transaction(conn):
        if not member.is_manager and len(to_come(conn, member.id)) >= config.MAX_BOOKINGS:
            raise Conflict(f"you have {config.MAX_BOOKINGS} bookings to come, and that is as many as one can hold")
        clash = conn.execute(
            "SELECT 1 FROM bookings WHERE room_id = ? AND cancelled IS NULL AND starts_at < ? AND ends_at > ?",
            (room.id, clock.text(ends_at), clock.text(starts_at)),
        ).fetchone()
        if clash:
            raise Conflict(f"{room.name} is taken at that time")
        booking_id = conn.execute(
            "INSERT INTO bookings (room_id, member_id, starts_at, ends_at, booked_at) VALUES (?, ?, ?, ?, ?)",
            (room.id, member.id, clock.text(starts_at), clock.text(ends_at), clock.text()),
        ).lastrowid
    return load(conn, booking_id)


def load(conn, booking_id):
    row = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if row is None:
        raise NotFound(f"no booking {booking_id}")
    return _booking(row)


def cancel(conn, member, booking_id):
    """Cancels a booking, for free or late. Opens a transaction."""
    with transaction(conn):
        booking = load(conn, booking_id)
        if booking.member_id != member.id and not member.is_manager:
            raise Forbidden("this is somebody else's booking")
        if booking.cancelled:
            raise Conflict("this booking was cancelled")
        if booking.starts_at <= clock.now():
            raise Conflict("this booking has begun")
        in_time = booking.starts_at - clock.now() >= dt.timedelta(hours=config.FREE_CANCEL_HOURS)
        conn.execute("UPDATE bookings SET cancelled = ? WHERE id = ?", ("free" if in_time else "late", booking.id))
    return load(conn, booking_id)


def drop_to_come(conn, member_id):
    """Cancels all that a member has to come, for free. The caller is inside a transaction."""
    conn.execute(
        "UPDATE bookings SET cancelled = 'free' WHERE member_id = ? AND starts_at > ? AND cancelled IS NULL",
        (member_id, clock.text()),
    )


def on_day(conn, room_id, day):
    """What is booked in a room on a day, in order."""
    rows = conn.execute(
        "SELECT * FROM bookings WHERE room_id = ? AND substr(starts_at, 1, 10) = ? AND cancelled IS NULL"
        " ORDER BY starts_at",
        (room_id, day.isoformat()),
    )
    return [_booking(row) for row in rows]


def counted(conn, member_id, year, month):
    """The bookings of a month that count for a member, with those cancelled late."""
    start, after = clock.month_bounds(year, month)
    rows = conn.execute(
        "SELECT * FROM bookings WHERE member_id = ? AND starts_at >= ? AND starts_at < ?"
        " AND (cancelled IS NULL OR cancelled = 'late') ORDER BY starts_at, id",
        (member_id, clock.text(start), clock.text(after)),
    )
    return [_booking(row) for row in rows]
