"""How full the sailings were, for the morning meeting."""
from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Sailed:
    route: str
    weekday: int  # 0 is Monday
    hour: int
    seats: int
    passengers: int


@dataclass(frozen=True)
class Row:
    route: str
    weekday: int
    hour: int
    sailings: int
    share: float
    remark: str


DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def rows(sailed, config):
    """One row for each route, weekday and hour. A slot with fewer than three sailings says too little and is left out."""
    low, high = (float(config.get_decimal(f"reports.{name}")) for name in ("low", "high"))
    slots = defaultdict(list)
    for sailing in sailed:
        slots[(sailing.route, sailing.weekday, sailing.hour)].append(sailing)
    out = []
    for (route, weekday, hour), found in sorted(slots.items()):
        seats = sum(sailing.seats for sailing in found)
        if len(found) < 3 or not seats:
            continue
        share = sum(sailing.passengers for sailing in found) / seats
        remark = "take it out?" if share < low else "add one?" if share > high else ""
        out.append(Row(route, weekday, hour, len(found), share, remark))
    return out


def as_text(found, config):
    out = [config.get("reports.heading"), ""]
    route = None
    for row in found:
        if row.route != route:
            route = row.route
            out.append(route)
        out.append(f"  {DAYS[row.weekday]} {row.hour:02d}:00  {row.share:4.0%} of {row.sailings} sailings  {row.remark}".rstrip())
    return "\n".join(out) + "\n"


def write(found, day, config):
    folder = config.get_path("reports.folder")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"occupancy-{day.isoformat()}.txt"
    path.write_text(as_text(found, config), encoding="utf-8")
    return path
