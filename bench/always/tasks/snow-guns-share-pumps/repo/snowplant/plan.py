"""Reads the plan of a night. docs/plan.md describes the file."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from snowplant.errors import PlanError
from snowplant.night import Run

DAY = 24 * 60


@dataclass
class Plan:
    starts: int  # minutes since midnight
    length: int  # minutes
    house: dict
    guns: dict
    runs: list = field(default_factory=list)
    pumps: list = field(default_factory=list)  # (seconds after the start, water or None, air or None)


def minutes(text):
    try:
        hours, rest = text.split(":")
        if len(rest) != 2 or not (0 <= int(hours) < 24 and 0 <= int(rest) < 60):
            raise ValueError
    except (ValueError, AttributeError):
        raise PlanError(f"{text!r} isn't a time such as 18:30") from None
    return int(hours) * 60 + int(rest)


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as error:
        raise PlanError(f"{path}: {error}") from None
    return read(data)


def read(data):
    for name in ("starts", "ends", "house", "guns", "runs"):
        if name not in data:
            raise PlanError(f"the plan has no {name!r}")
    starts = minutes(data["starts"])
    length = (minutes(data["ends"]) - starts) % DAY
    plan = Plan(starts, length, data["house"], data["guns"])
    if not data["runs"]:
        raise PlanError("the plan has no runs")
    for name, gun in plan.guns.items():
        if gun["water"] > plan.house["water"] or gun["air"] > plan.house["air"]:
            raise PlanError(f"{name} takes more than the pump house gives")

    def after(text):
        found = (minutes(text) - starts) % DAY
        if found >= length:
            raise PlanError(f"{text} isn't in the night")
        return found * 60

    for run in data["runs"]:
        if run["gun"] not in plan.guns:
            raise PlanError(f"there is no gun {run['gun']!r}")
        if run["minutes"] <= 0:
            raise PlanError(f"{run['gun']} at {run['at']} has no minutes")
        plan.runs.append(Run(run["gun"], after(run["at"]), run["minutes"]))
    for change in data.get("pumps", []):
        plan.pumps.append((after(change["at"]), change.get("water"), change.get("air")))
    return plan
