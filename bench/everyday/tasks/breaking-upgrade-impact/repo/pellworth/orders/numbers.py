"""Order numbers that people can read out on the phone: the day, a dash and a number that starts at 1 each day."""
import datetime as dt

from pellworth.infra import db
from pellworth.infra.caches import COUNTERS

DAY_STARTS = dt.time(4, 0)  # the night shift still belongs to the day before


def shop_day(now: dt.datetime) -> dt.date:
    return (now - dt.timedelta(hours=DAY_STARTS.hour)).date()


def next_number(now: dt.datetime) -> str:
    day = shop_day(now)
    key = f"order-no:{day:%Y%m%d}"
    if not COUNTERS.exists(key):
        with COUNTERS.lock("order-no"):
            start_from_database(key, day)
    number = COUNTERS.incr(key)
    COUNTERS.expire_at(key, dt.datetime.combine(day + dt.timedelta(days=2), DAY_STARTS))
    return f"{day:%y%m%d}-{number:04d}"


def start_from_database(key: str, day: dt.date) -> None:
    """After a restart of the cache, go on from the highest number that was given out."""
    row = db.one("SELECT max(number_of_day) AS highest FROM orders WHERE shop_day = %s", day)
    COUNTERS.set(key, (row and row["highest"]) or 0, only_if_absent=True)


def parse(number: str) -> dt.date:
    """The day of an order number, for whoever has only that. A ValueError when it isn't one of ours."""
    day, _, rest = number.strip().partition("-")
    if len(rest) < 4 or not rest.isdigit():
        raise ValueError(f"not an order number: {number!r}")
    return dt.datetime.strptime(day, "%y%m%d").date()
