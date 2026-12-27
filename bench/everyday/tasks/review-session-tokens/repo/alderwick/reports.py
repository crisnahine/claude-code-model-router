"""What the front desk reads in the morning, as text."""
import datetime as dt

from alderwick import clock, opening_hours, rooms


def front_desk(conn, house):
    """Who comes to a house today, by time and room."""
    today = clock.now().date().isoformat()
    rows = conn.execute(
        "SELECT b.starts_at, b.ends_at, r.name AS room, m.name FROM bookings b JOIN rooms r ON r.id = b.room_id"
        " JOIN members m ON m.id = b.member_id"
        " WHERE r.house = ? AND substr(b.starts_at, 1, 10) = ? AND b.cancelled IS NULL ORDER BY b.starts_at, r.name",
        (house, today),
    ).fetchall()
    lines = [f"{house}, {today}"]
    lines += [f"{r['starts_at'][11:16]}-{r['ends_at'][11:16]}  {r['room']:<16}{r['name']}" for r in rows]
    if not rows:
        lines.append("Nobody has booked a room.")
    return "\n".join(lines) + "\n"


def _open_hours(year, month):
    """The hours that the houses were open in a month."""
    day, after = clock.month_bounds(year, month)
    total = 0
    while day < after:
        hours = opening_hours.hours_of(day.date())
        total += hours[1].hour - hours[0].hour if hours else 0
        day += dt.timedelta(days=1)
    return total


def usage(conn, year, month):
    """How well the rooms were used in a month. One line for each room: hours booked and their part of the hours that we were open."""
    start, after = clock.month_bounds(year, month)
    minutes = {}
    for row in conn.execute(
        "SELECT room_id, starts_at, ends_at FROM bookings WHERE starts_at >= ? AND starts_at < ? AND cancelled IS NULL",
        (clock.text(start), clock.text(after)),
    ):
        length = clock.parse(row["ends_at"]) - clock.parse(row["starts_at"])
        minutes[row["room_id"]] = minutes.get(row["room_id"], 0) + length // dt.timedelta(minutes=1)
    available = _open_hours(year, month)
    lines = [f"Rooms in {year:04d}-{month:02d}, open for {available} hours", ""]
    for room in rooms.every(conn):
        booked = minutes.get(room.id, 0) / 60
        share = 100 * booked / available if available else 0
        lines.append(f"{room.house:<12}{room.name:<16}{booked:>7.2f} h{share:>6.1f} %")
    return "\n".join(lines) + "\n"
