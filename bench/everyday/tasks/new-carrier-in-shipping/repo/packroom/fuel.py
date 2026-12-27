"""Fuel percentages. The office enters them in config/fuel.json when a carrier announces new ones."""
from datetime import date

from packroom import files


def rate(code, day):
    """The carrier's fuel percentage on `day`, as a string for money.percent."""
    found = None
    for entry in sorted(files.read_json("config/fuel.json").get(code, []), key=lambda e: e["from"]):
        if date.fromisoformat(entry["from"]) <= day:
            found = entry["percent"]
    if found is None:
        raise LookupError(f"config/fuel.json has no percentage of {code} for {day}")
    return found
