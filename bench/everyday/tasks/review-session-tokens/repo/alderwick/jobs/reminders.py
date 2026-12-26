"""Mails everybody who has a booking today."""
from alderwick import clock, mail


def run(conn):
    """One mail for each member, with all of today's bookings. Returns how many mails."""
    rows = conn.execute(
        "SELECT m.name, m.email, r.name AS room, r.house, b.starts_at FROM bookings b"
        " JOIN members m ON m.id = b.member_id JOIN rooms r ON r.id = b.room_id"
        " WHERE substr(b.starts_at, 1, 10) = ? AND b.starts_at > ? AND b.cancelled IS NULL"
        " ORDER BY m.id, b.starts_at",
        (clock.now().date().isoformat(), clock.text()),
    )
    by_member = {}
    for row in rows:
        by_member.setdefault((row["email"], row["name"]), []).append(
            f"  {row['starts_at'][11:16]}  {row['room']}, {row['house']}"
        )
    for (email, name), lines in by_member.items():
        mail.send(conn, email, "Your rooms today", f"Good morning {name},\n\n" + "\n".join(lines) + "\n")
    return len(by_member)
