"""Booking a place in a lane, and giving it back."""
from datetime import timedelta

from lanebook import clock, prices, timetable
from lanebook.errors import ApiError

FREE_UNTIL = timedelta(hours=2)


def show(row):
    return {"id": row["id"], "slot": row["slot"], "lane": row["lane"], "name": row["name"], "price_cents": row["price_cents"],
            "booked_at": row["booked_at"], "cancelled_at": row["cancelled_at"], "charged": bool(row["charged"])}


def get(store, booking_id):
    row = store.one("SELECT * FROM bookings WHERE id = ?", booking_id)
    if row is None:
        raise ApiError("not_found", f"there is no booking {booking_id}")
    return show(row)


def book(store, now, slot_id, lane, name, born):
    with store.transaction():
        slot = timetable.slot(store, slot_id)
        pool = timetable.pool(slot["pool"])
        if lane not in slot["lanes"].split():
            raise ApiError("not_found", f"lane {lane} isn't open in {slot_id}")
        if lane in pool["clubs"]:
            raise ApiError("club_lane", f"lane {lane} belongs to {pool['clubs'][lane]}")
        starts = clock.from_stamp(slot["starts_at"])
        if now >= starts:
            raise ApiError("slot_over", f"{slot_id} has begun")
        taken = store.one("SELECT count(*) AS n FROM bookings WHERE slot = ? AND lane = ? AND cancelled_at IS NULL", slot_id, lane)
        if taken["n"] >= pool["places_in_a_lane"]:
            raise ApiError("lane_full", f"lane {lane} is full in {slot_id}")
        price = prices.of_slot(slot["kind"], born, starts.year)
        booking = store.run("INSERT INTO bookings (slot, lane, name, price_cents, booked_at) VALUES (?, ?, ?, ?, ?)",
                            slot_id, lane, name, price, clock.stamp(now))
        store.run("INSERT INTO outbox (kind, booking, created_at) VALUES ('booked', ?, ?)", booking, clock.stamp(now))
        return get(store, booking)


def cancel(store, now, booking_id):
    with store.transaction():
        booking = get(store, booking_id)
        if booking["cancelled_at"] is not None:
            raise ApiError("already_cancelled", f"booking {booking_id} was cancelled at {booking['cancelled_at']}")
        starts = clock.from_stamp(timetable.slot(store, booking["slot"])["starts_at"])
        if now >= starts:
            raise ApiError("slot_over", f"{booking['slot']} has begun")
        charged = starts - now < FREE_UNTIL
        store.run("UPDATE bookings SET cancelled_at = ?, charged = ? WHERE id = ?", clock.stamp(now), int(charged), booking_id)
        store.run("INSERT INTO outbox (kind, booking, created_at) VALUES ('cancelled', ?, ?)", booking_id, clock.stamp(now))
        return get(store, booking_id)
