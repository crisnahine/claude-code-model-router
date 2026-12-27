"""The calendar file of a course, which phones subscribe to."""
from . import plan
from .days import on_clock

DOMAIN = "termbook.tarnholt.example"


def _stamp(day, minutes):
    return f"{day:%Y%m%d}T{on_clock(minutes).replace(':', '')}00"


def lines(school, course):
    yield "BEGIN:VCALENDAR"
    yield "VERSION:2.0"
    yield f"PRODID:-//{school.name}//termbook//EN"
    for lesson in plan.lessons(school, course):
        yield "BEGIN:VEVENT"
        yield f"UID:{course.id}-{lesson.number}@{DOMAIN}"
        yield f"DTSTART:{_stamp(lesson.day, lesson.start)}"
        yield f"DTEND:{_stamp(lesson.day, lesson.start + lesson.minutes)}"
        yield f"SUMMARY:{course.title}, lesson {lesson.number}"
        yield f"LOCATION:{school.buildings[course.building]}, room {course.room}"
        yield f"STATUS:{'CONFIRMED' if lesson.held else 'CANCELLED'}"
        yield "END:VEVENT"
    yield "END:VCALENDAR"
