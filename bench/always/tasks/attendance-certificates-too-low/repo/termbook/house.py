"""Pages about the buildings: the notice at the door, the days a building is open, and the rooms of a day."""
from . import plan
from .days import on_clock, span


def notice(school, building, since):
    """What hangs at the door: the closed days that aren't over yet."""
    yield f"{school.buildings[building]} is closed"
    runs = school.closures(building).runs(since)
    for run in runs:
        yield f"  {span(run.first, run.last)}: {run.reason}"
    if not runs:
        yield "  on no day that we know of"


def openings(school, building, first, last):
    """The days on which the caretaker opens the building."""
    for start, end in school.closures(building).open_days(first, last):
        yield f"{span(start, end)}  {(end - start).days + 1}"


def rooms(school, day):
    """Which course is in which room on a day."""
    for building, name in school.buildings.items():
        closure = school.closures(building).on(day)
        if closure:
            yield f"{name}: closed, {closure.reason}"
            continue
        yield f"{name}:"
        here = [(lesson.start, course.room, lesson) for course in school.courses.values() if course.building == building
                for lesson in plan.lessons(school, course) if lesson.held and lesson.day == day]
        for start, room, lesson in sorted(here):
            yield f"  {on_clock(start)}  room {room}  {lesson.course}, lesson {lesson.number}, {lesson.teacher}"
