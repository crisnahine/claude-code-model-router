"""The timetable of a season, and the buses that leave a stop. docs/timetable.md describes the files."""
import json
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path

WEEK = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


@dataclass(frozen=True)
class Departure:
    at: datetime
    line: str
    to: str
    cancelled: bool
    last: bool = False


def minutes(text):
    """Minutes since the midnight on which the day of service began: "24:50" is 1490."""
    hours, rest = text.split(":")
    return int(hours) * 60 + int(rest)


class Timetable:
    def __init__(self, data, changes):
        self.first = date.fromisoformat(data["season"]["first"])
        self.last = date.fromisoformat(data["season"]["last"])
        self.routes = data["routes"]
        self.changes = changes

    @classmethod
    def load(cls, folder):
        folder = Path(folder)
        data = json.loads((folder / "timetable.json").read_text(encoding="utf-8"))
        changes = json.loads((folder / "changes.json").read_text(encoding="utf-8"))
        return cls(data, changes)

    def stops(self):
        """The names of all stops, each once, in the order in which the routes have them."""
        return list(dict.fromkeys(stop["name"] for route in self.routes for stop in route["stops"]))

    def departures(self, stop, day):
        """All that leaves a stop on a day of service, in order of time."""
        if not self.first <= day <= self.last:
            return []
        midnight = datetime(day.year, day.month, day.day)
        cancelled = {(entry["line"], entry["route"], minutes(entry["start"])) for entry in self.changes.get(day.isoformat(), [])}
        found = []
        for route in self.routes:
            terminus = route["stops"][-1]["name"]
            for run in route["runs"]:
                offset = _minutes_to(stop, route, run)
                if offset is None or WEEK[day.weekday()] not in run["days"]:
                    continue
                for start in _starts(run):
                    found.append(Departure(midnight + timedelta(minutes=start + offset), route["line"],
                                           run.get("ends", terminus), (route["line"], terminus, start) in cancelled))
        # A later one replaces an earlier one here, so what stays is the last that goes for each line and destination.
        latest = {(one.line, one.to): one.at for one in sorted(found, key=_order) if not one.cancelled}
        return sorted((replace(one, last=not one.cancelled and one.at == latest[one.line, one.to]) for one in found), key=_order)

    def after(self, stop, now, count):
        """The next departures from a stop, from `now` on, up to the end of the next day of service."""
        found = []
        for days in (-1, 0, 1):  # the buses after midnight are yesterday's
            found += self.departures(stop, now.date() + timedelta(days=days))
        return [departure for departure in sorted(found, key=_order) if departure.at >= now][:count]


def _order(departure):
    return departure.at, departure.line, departure.to


def _starts(run):
    starts = [minutes(text) for text in run["starts"]]
    if "every" in run:
        starts += range(starts[-1] + run["every"], minutes(run["until"]) + 1, run["every"])
    return starts


def _minutes_to(stop, route, run):
    """How long after its start a bus of this run leaves the stop, or None if nobody can get on there."""
    for place in route["stops"]:
        if place["name"] == run.get("ends"):
            return None
        if place["name"] == stop:
            last = place is route["stops"][-1]
            return None if last or stop in run.get("skips", []) else place["minutes"]
    return None
