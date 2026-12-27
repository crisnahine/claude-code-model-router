"""Reads the files in data/. docs/data.md says what is in them."""
import csv
import json
from datetime import date
from pathlib import Path
from typing import List, NamedTuple, Optional

from .closures import Closure, Closures
from .days import WEEKDAYS, clock, day


class Slot(NamedTuple):
    """A weekday on which a course meets."""
    weekday: int
    start: int
    minutes: int


class Course(NamedTuple):
    id: str
    title: str
    building: str
    room: str
    teacher: str
    planned_on: date
    first_day: date
    lessons: int
    slots: List[Slot]


class Change(NamedTuple):
    course: str
    lesson: int
    kind: str
    day: Optional[date]
    start: Optional[int]
    teacher: str


class Participant(NamedTuple):
    id: str
    name: str
    course: str
    from_lesson: int


class Entry(NamedTuple):
    lesson: int
    participant: str
    kind: str
    minutes: int


class NotFound(LookupError):
    pass


class School:
    def __init__(self, folder):
        self.folder = Path(folder)
        about = json.loads((self.folder / "school.json").read_text(encoding="utf-8"))
        self.name, self.town, self.buildings = about["name"], about["town"], about["buildings"]
        self.courses = {one["id"]: _course(one) for one in about["courses"]}
        rows = [Closure(day(r["first"]), day(r["last"]), r["building"], day(r["announced"]), r["reason"])
                for r in self._rows("closures.csv")]
        self._closures = {building: Closures(rows, building) for building in self.buildings}
        self.changes = [Change(r["course"], int(r["lesson"]), r["change"], day(r["day"]) if r["day"] else None,
                               clock(r["start"]) if r["start"] else None, r["teacher"]) for r in self._rows("changes.csv")]
        self.participants = {r["id"]: Participant(r["id"], r["name"], r["course"], int(r["from_lesson"] or 1))
                             for r in self._rows("participants.csv")}

    def _rows(self, name):
        with open(self.folder / name, encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))

    def course(self, course_id):
        if course_id not in self.courses:
            raise NotFound(f"no course {course_id}")
        return self.courses[course_id]

    def participant(self, participant_id):
        if participant_id not in self.participants:
            raise NotFound(f"no participant {participant_id}")
        return self.participants[participant_id]

    def in_course(self, course_id):
        return [one for one in self.participants.values() if one.course == course_id]

    def closures(self, building):
        if building not in self._closures:
            raise NotFound(f"no building {building}")
        return self._closures[building]

    def register(self, course_id):
        """What teachers entered for a course, or nothing when no lesson has been entered yet."""
        if not (self.folder / "register" / f"{course_id}.csv").exists():
            return []
        out = []
        for row in self._rows(f"register/{course_id}.csv"):
            kind, _, minutes = row["entry"].partition(" ")
            out.append(Entry(int(row["lesson"]), row["participant"], kind, int(minutes or 0)))
        return out


def _course(one):
    slots = [Slot(WEEKDAYS.index(s["weekday"]), clock(s["start"]), s["minutes"]) for s in one["slots"]]
    return Course(one["id"], one["title"], one["building"], one["room"], one["teacher"], day(one["planned_on"]),
                  day(one["first_day"]), one["lessons"], sorted(slots))
