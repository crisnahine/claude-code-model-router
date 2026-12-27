"""When the next van comes. The times are in config/carriers.json, the days without vans in data/holidays.csv."""
from datetime import date, datetime, time, timedelta

from packroom import files

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
READY = timedelta(minutes=30)  # a parcel has to be at the dock this long before the van


def settings(code):
    """Our account with the carrier and its vans, from config/carriers.json."""
    try:
        return files.read_json("config/carriers.json")[code]
    except KeyError:
        raise LookupError(f"config/carriers.json has no entry for {code}") from None


def holidays():
    return {date.fromisoformat(row["day"]) for row in files.read_rows("data/holidays.csv")}


def next_pickup(code, packed):
    """The van that a parcel catches which is packed at `packed`, a datetime in the time of the dock."""
    vans, closed = settings(code)["vans"], holidays()
    for ahead in range(0, 31):
        day = packed.date() + timedelta(days=ahead)
        at = vans.get(DAYS[day.weekday()])
        if at is None or day in closed:
            continue
        van = datetime.combine(day, time.fromisoformat(at))
        if packed + READY <= van:
            return van
    raise LookupError(f"{code} has no van in the 30 days after {packed:%Y-%m-%d}")
