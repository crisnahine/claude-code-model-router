"""How much of a course somebody attended. docs/attendance.md has the rules."""
from typing import NamedTuple

from . import plan

UNIT = 45


class Attendance(NamedTuple):
    counted: int  # minutes of the lessons that count
    attended: int
    missed: int  # lessons that count and were missed as a whole

    @property
    def percent(self):
        return self.attended * 100 // self.counted if self.counted else 0

    @property
    def units(self):
        return self.attended // UNIT, self.counted // UNIT


def of(school, participant):
    lessons = [lesson for lesson in plan.lessons(school, school.course(participant.course))
               if lesson.held and lesson.number >= participant.from_lesson]
    entries = {entry.lesson: entry for entry in school.register(participant.course) if entry.participant == participant.id}
    counted = attended = missed = 0
    for lesson in lessons:
        there = _minutes(lesson, entries.get(lesson.number))
        if there is None:
            continue
        counted += lesson.minutes
        attended += there
        missed += there == 0
    return Attendance(counted, attended, missed)


def _minutes(lesson, entry):
    """How long somebody was in this lesson, or None when it doesn't count for them."""
    if entry is None:
        return lesson.minutes
    if entry.kind == "excused":
        return None
    if entry.kind == "absent" or entry.minutes * 2 > lesson.minutes:
        return 0
    return lesson.minutes - entry.minutes


def table(school, course):
    """The attendance of everybody in a course, one line each."""
    yield f"{course.id}  {course.title}"
    for participant in school.in_course(course.id):
        found = of(school, participant)
        yield f"{participant.id}  {participant.name:<24} {found.percent:>3}%  missed {found.missed}"
