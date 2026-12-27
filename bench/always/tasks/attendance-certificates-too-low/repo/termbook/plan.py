"""The lessons of a course, from its plan, the closures and the changes. docs/timetable.md has the rules."""
from datetime import date
from typing import NamedTuple, Optional

from .closures import Closure
from .days import ONE


class Lesson(NamedTuple):
    course: str
    number: int
    day: date
    start: int
    minutes: int
    teacher: str
    held: bool
    closure: Optional[Closure]  # what the lesson fell to, if it was a closure


def lessons(school, course):
    """Every lesson of the course in the order of its numbers, those that were cancelled included."""
    closures = school.closures(course.building)
    out = _planned(course, closures)
    for change in school.changes:
        if change.course == course.id and 1 <= change.lesson <= len(out):
            out[change.lesson - 1] = _changed(out[change.lesson - 1], change)
    return [_checked(lesson, closures) for lesson in out]


def _planned(course, closures):
    out, day = [], course.first_day
    while len(out) < course.lessons:
        for slot in course.slots:
            if slot.weekday != day.weekday() or len(out) == course.lessons:
                continue
            closure = closures.on(day)
            if closure and closure.announced <= course.planned_on:
                continue
            out.append(Lesson(course.id, len(out) + 1, day, slot.start, slot.minutes, course.teacher, True, None))
        day += ONE
    return out


def _changed(lesson, change):
    if change.kind == "moved":
        return lesson._replace(day=change.day, start=lesson.start if change.start is None else change.start)
    if change.kind == "teacher":
        return lesson._replace(teacher=change.teacher)
    if change.kind == "off":
        return lesson._replace(held=False)
    raise ValueError(f"{lesson.course}, lesson {lesson.number}: no such change as {change.kind}")


def _checked(lesson, closures):
    closure = closures.on(lesson.day)
    return lesson._replace(held=False, closure=closure) if closure and lesson.held else lesson
