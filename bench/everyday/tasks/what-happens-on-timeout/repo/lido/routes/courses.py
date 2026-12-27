from lido.errors import PaymentError, SoldOut
from lido.routes import customer_of, field
from lido.services import courses
from lido.web.router import created, ok, route


@route("GET", "/v1/courses")
def upcoming(app, request):
    names = ("id", "title", "price", "status", "free")
    return ok("course.list", courses=[{name: row[name] for name in names} for row in courses.upcoming(app)])


@route("POST", "/v1/courses/{course_id}/enrolments",
       errors={SoldOut: (409, "course.full"), PaymentError: (402, "course.not_paid")})
def enrol(app, request, course_id):
    enrolment = courses.enrol(app, course_id, customer_of(request), field(request, "swimmer"), field(request, "card_token"))
    return created("course.enrolled", id=enrolment["id"], course_id=course_id, swimmer=enrolment["swimmer"])


@route("POST", "/v1/courses/{course_id}/waiting-list", errors={SoldOut: (409, "course.waiting_list_full")})
def wait(app, request, course_id):
    place = courses.wait(app, course_id, customer_of(request), field(request, "swimmer"))
    return created("course.on_waiting_list", **place)
