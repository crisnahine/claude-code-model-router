"""Pools and slots: from the weekly timetable in seed/ to the slots of a day."""
import csv
import json
from datetime import date, datetime, time, timedelta

from lanebook import clock
from lanebook.errors import ApiError
from lanebook.settings import ROOT

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def pools():
    with open(ROOT / "config" / "pools.json", encoding="utf-8") as f:
        return json.load(f)


def pool(name):
    try:
        return pools()[name]
    except KeyError:
        raise ApiError("not_found", f"there is no pool {name}") from None


def weekly():
    with open(ROOT / "seed" / "timetable.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def slots_of(row, day):
    """The slots that a line of the timetable gives on one day. What doesn't fit in before the end is left out."""
    if DAYS[day.weekday()] not in row["days"].split():
        return
    length = timedelta(minutes=int(row["minutes"]))
    start = datetime.combine(day, time.fromisoformat(row["start"]))
    end = datetime.combine(day, time.fromisoformat(row["end"]))
    while start + length <= end:
        yield {"id": f"{row['pool']}-{start:%Y%m%dT%H%M}", "pool": row["pool"], "kind": row["kind"], "lanes": row["lanes"],
               "starts_at": clock.stamp(clock.to_utc(start)), "ends_at": clock.stamp(clock.to_utc(start + length))}
        start += length


def fill(store, first, days):
    """Writes the slots of `days` days from `first` on. Slots that are there stay as they are."""
    added = 0
    with store.transaction():
        for ahead in range(days):
            for row in weekly():
                for slot in slots_of(row, first + timedelta(days=ahead)):
                    if store.one("SELECT id FROM slots WHERE id = ?", slot["id"]) is None:
                        store.run("INSERT INTO slots (id, pool, starts_at, ends_at, kind, lanes) VALUES (?, ?, ?, ?, ?, ?)",
                                  *(slot[k] for k in ("id", "pool", "starts_at", "ends_at", "kind", "lanes")))
                        added += 1
    return added


def last_day(store):
    """The last day that has slots, or None."""
    row = store.one("SELECT max(starts_at) AS last FROM slots")
    return clock.local(clock.from_stamp(row["last"])).date() if row["last"] else None


def slot(store, slot_id):
    found = store.one("SELECT * FROM slots WHERE id = ?", slot_id)
    if found is None:
        raise ApiError("not_found", f"there is no slot {slot_id}")
    return found


def day(store, name, on):
    """The slots of a pool on a day, with the places left in each lane. A club's lane has the club instead."""
    place, begins = pool(name), clock.to_utc(datetime.combine(on, time()))
    rows = store.all("SELECT * FROM slots WHERE pool = ? AND starts_at >= ? AND starts_at < ? ORDER BY starts_at", name,
                     clock.stamp(begins), clock.stamp(clock.to_utc(datetime.combine(on + timedelta(days=1), time()))))
    found = []
    for row in rows:
        taken = {r["lane"]: r["n"] for r in store.all(
            "SELECT lane, count(*) AS n FROM bookings WHERE slot = ? AND cancelled_at IS NULL GROUP BY lane", row["id"])}
        lanes = []
        for lane in sorted(row["lanes"].split(), key=place["lanes"].index):
            if lane in place["clubs"]:
                lanes.append({"lane": lane, "club": place["clubs"][lane]})
            else:
                lanes.append({"lane": lane, "left": place["places_in_a_lane"] - taken.get(lane, 0)})
        found.append({"id": row["id"], "kind": row["kind"], "starts_at": row["starts_at"], "ends_at": row["ends_at"], "lanes": lanes})
    return found


def parse_day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ApiError("bad_request", "day has the form 2026-12-07") from None
