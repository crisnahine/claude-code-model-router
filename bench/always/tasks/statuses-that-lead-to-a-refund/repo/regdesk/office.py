"""What the staff do at the desk."""
from datetime import timedelta

from .statuses import (ABSENT, CONFIRMED, DRAFT, EXCUSED, INVOICED, MERGED, ON_HOLD, PAPERS_IN, PAYMENT_DUE, REJECTED,
                       SUBMITTED, TAKES_PLACE, WAITLISTED)
from .store import expect


def register_for_company(store, company, session, candidates):
    """An employer sends a list. It gets one invoice at the end of the month, whatever happens to the single names."""
    return [store.add(candidate, session, INVOICED, company) for candidate in candidates]


def accept(store, settings, registration, papers=True):
    """The first look at a registration: it gets a place, or it waits for one."""
    expect(registration, SUBMITTED, PAPERS_IN)
    if not papers and settings.getboolean("registration", "hold_incomplete"):
        store.move(registration, ON_HOLD, "no copy of the ID")
        return
    if store.places_left(registration.session, TAKES_PLACE) < 1:
        store.move(registration, WAITLISTED, "no place left")
        return
    ask_for_payment(store, settings, registration, PAYMENT_DUE, "accepted")


def ask_for_payment(store, settings, registration, status, note):
    due = store.today + timedelta(days=settings.getint("registration", "days_to_pay"))
    store.change(registration, reference=f"VLC-{registration.id:06}", due_on=due.isoformat())
    store.move(registration, status, note)


def reject(store, registration, reason):
    """Whoever is too young, or has passed this exam already. Nobody has paid at this point."""
    expect(registration, SUBMITTED, PAPERS_IN)
    store.move(registration, REJECTED, reason)


def merge(store, registration, other):
    """Two registrations of one candidate for the same session: the later one goes into the first."""
    expect(registration, DRAFT, SUBMITTED, WAITLISTED)
    store.move(registration, MERGED, f"into {other.id}")


def confirm_company(store, registration):
    expect(registration, INVOICED)
    store.move(registration, CONFIRMED, f"list of {registration.company}")


def doctors_note(store, registration):
    expect(registration, ABSENT)
    store.move(registration, EXCUSED, "doctor's note")
