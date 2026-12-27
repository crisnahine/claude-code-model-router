"""What teachers are paid for. docs/pay.md has the rules."""
from . import plan
from .days import on_clock, short

NOTICE = 7


def paid(lesson):
    """Whether the teacher is paid for this lesson."""
    if lesson.held:
        return True
    return lesson.closure is not None and (lesson.day - lesson.closure.announced).days < NOTICE


def lines(school, teacher, first, last):
    """The paid lessons of a teacher from `first` to `last`, by day, and their sum."""
    own = [lesson for course in school.courses.values() for lesson in plan.lessons(school, course)
           if lesson.teacher == teacher and first <= lesson.day <= last and paid(lesson)]
    for lesson in sorted(own, key=lambda one: (one.day, one.start, one.course)):
        note = "" if lesson.held else "  short notice"
        yield f"{short(lesson.day):<10}  {on_clock(lesson.start)}  {lesson.course}  {lesson.minutes} min{note}"
    yield f"{sum(lesson.minutes for lesson in own) / 60:.2f} hours"
