"""The certificate of attendance."""
from . import attendance, plan
from .days import long

NEEDED = 80


def certificate(school, participant):
    """The lines of the certificate, or the one line that says why there is none."""
    course = school.course(participant.course)
    found = attendance.of(school, participant)
    if found.percent < NEEDED:
        return [f"No certificate: {participant.name} attended {found.percent}% of {course.id}, and {NEEDED}% are needed."]
    held = [lesson.day for lesson in plan.lessons(school, course) if lesson.held]
    attended, counted = found.units
    return ["CERTIFICATE OF ATTENDANCE", "", participant.name, f"took part in the course {course.title} ({course.id})",
            f"from {long(min(held))} to {long(max(held))}.", "",
            f"Attended: {attended} of {counted} units of 45 minutes ({found.percent}%).", "", f"{school.name}, {school.town}"]
