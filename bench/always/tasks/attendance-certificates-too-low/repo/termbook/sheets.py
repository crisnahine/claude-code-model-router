"""The list of lessons of a course."""
from . import plan
from .days import on_clock, short


def lines(school, course):
    yield f"{course.id}  {course.title}  {school.buildings[course.building]}, room {course.room}"
    for lesson in plan.lessons(school, course):
        note = "" if lesson.held else f"  cancelled{': ' + lesson.closure.reason if lesson.closure else ''}"
        yield (f"{lesson.number:>3}  {short(lesson.day):<10}  {on_clock(lesson.start)}-{on_clock(lesson.start + lesson.minutes)}"
               f"  {lesson.teacher}{note}")
