"""The swimming school: courses, places and waiting lists."""
from lido.errors import Conflict, InvalidRequest, PaymentError, PaymentUncertain, SoldOut
from lido.services import mail


def upcoming(app) -> list:
    """The courses that can still be booked or waited for, each with the places that are free."""
    with app.db.transaction() as tx:
        rows = [row for row in tx.find("courses") if row["status"] != "over"]
        return [{**row, "free": max(0, row["places"] - _taken(tx, row["id"]))} for row in rows]


def enrol(app, course_id: int, customer_id: int, swimmer: str, card_token: str) -> dict:
    """Take a place and pay for it. The place is reserved first, so that two people can't pay for the last one."""
    if not swimmer or not card_token:
        raise InvalidRequest("a place needs a swimmer and a card")
    with app.db.transaction() as tx:
        course = tx.get("courses", course_id)
        if course["status"] == "over":
            raise Conflict(f"course {course_id} is over")
        taken = _taken(tx, course_id)
        if taken >= course["places"]:
            raise SoldOut(f"course {course_id} has no place left")
        enrolment_id = tx.insert("enrolments", status="reserved", course_id=course_id, customer_id=customer_id,
                                 swimmer=swimmer)
        if taken + 1 == course["places"]:
            tx.update("courses", course_id, status="full")
    try:
        payment = app.payments.sale("course", course["price"], card_token, enrolment_id)
    except PaymentUncertain as exc:
        with app.db.transaction() as tx:
            tx.update("enrolments", enrolment_id, payment_id=exc.payment_id)
        raise
    except PaymentError as exc:
        with app.db.transaction() as tx:
            tx.update("enrolments", enrolment_id, status="dropped", payment_id=exc.payment_id)
            tx.update("courses", course_id, status="open")
        raise
    return confirm(app, enrolment_id, payment.id)


def confirm(app, enrolment_id: int, payment_id: int) -> dict:
    with app.db.transaction() as tx:
        enrolment = tx.get("enrolments", enrolment_id)
        course = tx.get("courses", enrolment["course_id"])
        customer = tx.get("customers", enrolment["customer_id"])
        tx.update("enrolments", enrolment_id, status="confirmed", payment_id=payment_id)
        mail.queue(tx, "course_confirmed", customer["email"], title=course["title"], swimmer=enrolment["swimmer"])
        return tx.get("enrolments", enrolment_id)


def drop(app, enrolment_id: int) -> None:
    """Give a reserved place back."""
    with app.db.transaction() as tx:
        enrolment = tx.get("enrolments", enrolment_id)
        if enrolment["status"] == "reserved":
            tx.update("enrolments", enrolment_id, status="dropped")
            tx.update("courses", enrolment["course_id"], status="open")


def wait(app, course_id: int, customer_id: int, swimmer: str) -> dict:
    """A place on the waiting list, by the order of asking."""
    if not swimmer:
        raise InvalidRequest("who wants to swim?")
    with app.db.transaction() as tx:
        course = tx.get("courses", course_id)
        if course["status"] != "full":
            raise Conflict(f"course {course_id} is {course['status']}")
        waiting = tx.find("waiting", course_id=course_id, status="open")
        if len(waiting) >= app.settings["courses"]["waiting_list_size"]:
            raise SoldOut(f"the waiting list of course {course_id} is full")
        tx.insert("waiting", status="open", course_id=course_id, customer_id=customer_id, swimmer=swimmer)
        return {"course_id": course_id, "position": len(waiting) + 1}


def _taken(tx, course_id: int) -> int:
    return sum(row["status"] != "dropped" for row in tx.find("enrolments", course_id=course_id))
