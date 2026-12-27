"""Works off the table `jobs`. `python3 -m lido.jobs.runner` runs once a minute."""
import logging

from lido.errors import LidoError
from lido.services import courses, memberships, orders

log = logging.getLogger("lido.jobs")
WAIT = 10 * 60


def confirm_payment(app, payment_id: int, **how) -> None:
    """Find out whether an unsettled payment was made, and carry on from there with what it was for."""
    with app.db.transaction() as tx:
        payment = tx.get("payments", payment_id)
    if payment["status"] != "unsettled":
        return
    paid = app.payments.find_out(payment, **how)
    subject = int(payment["reference"])
    if payment["purpose"] == "order":
        orders.settle(app, subject, paid)
    elif payment["purpose"] == "course":
        if paid:
            courses.confirm(app, subject, payment_id)
        else:
            courses.drop(app, subject)
    elif payment["purpose"] == "membership":
        if paid:
            memberships.finish(app, subject, payment_id)
        else:
            with app.db.transaction() as tx:
                tx.update("renewals", subject, status="failed")


def release_reservation(app, key: str) -> None:
    """Free the amount that we reserved on a card and don't need."""
    app.payments.release(key)


KINDS = {"confirm_payment": confirm_payment, "release_reservation": release_reservation}


def run_due(app) -> int:
    """Do what is due, oldest first. A job that fails comes back later, each time after three times the wait."""
    now = app.clock.now()
    rules = app.settings["jobs"]
    with app.db.transaction() as tx:
        due = [job for job in tx.find("jobs", status="queued") if job["due_at"] <= now][:rules["batch"]]
    for job in due:
        try:
            KINDS[job["kind"]](app, **job["payload"])
        except LidoError as exc:
            tries = job["tries"] + 1
            log.warning("job %s (%s) failed %d times: %s", job["id"], job["kind"], tries, exc)
            status = "given_up" if tries >= rules["give_up_after"] else "queued"
            _mark(app, job, status=status, tries=tries, due_at=now + WAIT * 3 ** job["tries"])
        else:
            _mark(app, job, status="done")
    return len(due)


def _mark(app, job: dict, **values) -> None:
    with app.db.transaction() as tx:
        tx.update("jobs", job["id"], **values)


if __name__ == "__main__":
    import os

    from lido.app import create
    print(run_due(create(dsn=os.environ["LIDO_DSN"])), "jobs")
