"""A member's bookings as an iCalendar file, for calendar programs."""
import datetime as dt

from alderwick import clock

_LIMIT = 75


def _escape(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """Lines of at most 75 bytes, as the format wants. The lines after the first begin with a space."""
    out, current = [], b""
    for character in line:
        piece = character.encode("utf-8")
        if len(current) + len(piece) > _LIMIT:
            out.append(current)
            current = b" "
        current += piece
    return b"\r\n".join([*out, current])


def _stamp(moment):
    return moment.strftime("%Y%m%dT%H%M%SZ")


def feed(conn, member):
    """The bookings of the last 30 days and all to come."""
    since = clock.text(clock.now() - dt.timedelta(days=30))
    rows = conn.execute(
        "SELECT b.id, b.starts_at, b.ends_at, b.booked_at, r.name, r.house FROM bookings b"
        " JOIN rooms r ON r.id = b.room_id WHERE b.member_id = ? AND b.starts_at >= ? AND b.cancelled IS NULL"
        " ORDER BY b.starts_at, b.id",
        (member.id, since),
    )
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Alderwick//Bookings//EN"]
    lines.append(f"X-WR-CALNAME:{_escape(member.name)}")
    for row in rows:
        lines += [
            "BEGIN:VEVENT",
            f"UID:booking-{row['id']}@alderwick.example",
            f"DTSTAMP:{_stamp(clock.parse(row['booked_at']))}",
            f"DTSTART:{_stamp(clock.parse(row['starts_at']))}",
            f"DTEND:{_stamp(clock.parse(row['ends_at']))}",
            f"SUMMARY:{_escape(row['name'])}",
            f"LOCATION:{_escape(row['house'])}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return b"\r\n".join(_fold(line) for line in lines) + b"\r\n"
