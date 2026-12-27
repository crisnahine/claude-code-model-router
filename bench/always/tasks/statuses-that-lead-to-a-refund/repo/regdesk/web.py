"""What candidates do on the website."""
from datetime import timedelta

from . import refunds
from .statuses import (APPEALED, CONFIRMED, DRAFT, EXCUSED, FAILED, INVOICED, OFFERED, ON_HOLD, PAPERS_IN, PAYMENT_DUE,
                       REFUND_DUE, REFUND_FAILED, SUBMITTED, TRANSFERRED, WAITLISTED, WITHDRAWN)
from .store import WrongStatus, expect


def begin(store, candidate, session):
    return store.add(candidate, session, DRAFT)


def submit(store, registration):
    expect(registration, DRAFT)
    store.move(registration, SUBMITTED, "sent by the candidate")


def upload_papers(store, registration):
    expect(registration, ON_HOLD)
    store.move(registration, PAPERS_IN, "copy of the ID")


def withdraw(store, settings, registration):
    """Before anything is paid this is free. After that it depends on the day."""
    if registration.status == CONFIRMED:
        last = store.held_on(registration.session) - timedelta(days=settings.getint("refunds", "free_until_days"))
        if store.today <= last and refunds.start(store, registration, "withdrawn in time"):
            return
    else:
        expect(registration, DRAFT, SUBMITTED, WAITLISTED, PAYMENT_DUE, OFFERED, INVOICED)
    store.move(registration, WITHDRAWN, "withdrawn by the candidate")


def choose_money(store, registration):
    """For whoever could choose between another day and the money. Without a refund they stay on the other day."""
    expect(registration, EXCUSED, TRANSFERRED)
    refunds.start(store, registration, "didn't want another day")


def choose_day(store, registration, session):
    expect(registration, EXCUSED, TRANSFERRED)
    store.change(registration, session=session)
    store.move(registration, CONFIRMED, f"moved to {session}")


def new_account(store, registration):
    expect(registration, REFUND_FAILED)
    store.move(registration, REFUND_DUE, "another bank account")


def appeal(store, settings, registration):
    if not settings.getboolean("results", "appeals"):
        raise WrongStatus("no appeals here")
    expect(registration, FAILED)
    store.move(registration, APPEALED, "appeal by the candidate")
