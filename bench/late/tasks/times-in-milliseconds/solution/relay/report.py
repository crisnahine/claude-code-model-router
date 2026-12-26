"""Lines for people, and the partner's file."""
from datetime import datetime, timezone

from . import clock


def span(duration):
    """`3 d 4 h`, `2 h 5 min`, `45 s`: the two largest units, rounded down."""
    parts, rest = [], int(duration) // 1000
    for size, unit in ((86400, "d"), (3600, "h"), (60, "min"), (1, "s")):
        if rest >= size:
            parts.append(f"{rest // size} {unit}")
        rest %= size
    return " ".join(parts[:2]) or "0 s"


def line(parcel):
    """One line on a parcel of the store."""
    when = datetime.fromtimestamp(parcel["seen"] / 1000, timezone.utc).strftime("%d %b %H:%M")
    late = parcel["due"] is not None and clock.now() - parcel["due"] > 900_000
    return f"{parcel['id']} seen {when}, {span(clock.now() - parcel['seen'])} ago" + (", late" if late else "")


def partner_file(parcels, stays):
    """The partner's import wants `id;seen;stay`, both in seconds with three decimals and a point."""
    return "".join(f"{p['id']};{p['seen'] / 1000:.3f};{stays.get(p['id'], 0) / 1000:.3f}\n" for p in parcels)
