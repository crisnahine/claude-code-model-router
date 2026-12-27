"""Departures as text and as JSON. docs/screens.md and docs/posters.md say who reads them."""
import json


def fields(departure):
    return {"time": departure.at.isoformat(timespec="minutes"), "line": departure.line, "to": departure.to,
            "cancelled": departure.cancelled}


def as_json(departures, **about):
    return _dump([fields(departure) for departure in departures], about)


def for_screens(departures, **about):
    return _dump([{**fields(departure), "last": departure.last} for departure in departures], about)


def _dump(departures, about):
    return json.dumps({**about, "departures": departures}, indent=2, ensure_ascii=False)


def as_lines(departures, now):
    return "\n".join(_line(departure, now) for departure in departures) or "No more buses"


def _line(departure, now):
    wait = int((departure.at - now).total_seconds() // 60)
    note = "cancelled" if departure.cancelled else f"in {wait} min" if wait < 60 else ""
    line = f"{departure.at:%H:%M}  {departure.line:<4} {departure.to:<23} {note}".rstrip()
    return line + " - last bus" if departure.last else line


def as_poster(departures):
    """A paragraph for each line and destination, with the times of the day."""
    groups = {}
    for departure in departures:
        time = f"({departure.at:%H:%M})" if departure.cancelled else f"{departure.at:%H:%M}"
        groups.setdefault((departure.line, departure.to), []).append(time)
    return "\n\n".join(f"Line {line} to {to}\n" + " ".join(times) for (line, to), times in sorted(groups.items())) or "No buses"
