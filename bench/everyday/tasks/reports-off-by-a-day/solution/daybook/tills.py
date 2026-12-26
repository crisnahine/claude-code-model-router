"""Till logs: data/tills/<branch>/<date>.log, in the time that the till showed."""
import re
from datetime import date, datetime, time

from . import clock
from .errors import BadData
from .orders import Order

LINE = re.compile(r"(\d\d:\d\d:\d\d)(b?) (T\d+-\d+) (sale|refund) (\d+)")


def parse(path, day: date, zone) -> list:
    """The orders of one log."""
    found = []
    with open(path, encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            match = LINE.fullmatch(line.rstrip("\n"))
            if not match:
                raise BadData(path, number, "not a till line")
            shown, again, order, kind, total = match.groups()
            try:
                local = datetime.combine(day, time.fromisoformat(shown))
            except ValueError:
                raise BadData(path, number, f"no such time: {shown}") from None
            placed_at = local.replace(tzinfo=zone, fold=1 if again else 0).astimezone(clock.UTC)
            found.append(Order(order, "till", placed_at, kind, int(total)))
    return found


def read(data, branch, start: datetime, end: datetime) -> list:
    """The branch's orders in the logs that the time from start to end needs."""
    found = []
    for day in clock.dates_between(start.astimezone(branch.till_zone), end.astimezone(branch.till_zone)):
        path = data / "tills" / branch.id / f"{day}.log"
        if path.exists():
            found += parse(path, day, branch.till_zone)
    return found
