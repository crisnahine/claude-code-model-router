"""Plans, and how much of one a member has used. Credits are counted in eighths, so that no booking has to be rounded:
half a credit an hour, for a quarter of an hour, is one eighth."""
import dataclasses

from alderwick import bookings


@dataclasses.dataclass(frozen=True)
class Plan:
    price: int  # kronur a month
    credits: int  # in the price
    extra: int  # kronur for each credit beyond


PLANS = {
    "desk": Plan(price=32000, credits=4, extra=2400),
    "office": Plan(price=118000, credits=20, extra=2000),
    "guest": Plan(price=0, credits=0, extra=3200),
}


def used(conn, member_id, year, month):
    """What a member's bookings of a month use, in eighths of a credit."""
    half_credits = {row["id"]: row["half_credits"] for row in conn.execute("SELECT id, half_credits FROM rooms")}
    return sum(
        half_credits[booking.room_id] * ((booking.ends_at - booking.starts_at) // bookings.QUARTER)
        for booking in bookings.counted(conn, member_id, year, month)
    )


def over(plan, eighths_used):
    """What goes beyond a plan, in eighths of a credit."""
    return max(0, eighths_used - 8 * plan.credits)
