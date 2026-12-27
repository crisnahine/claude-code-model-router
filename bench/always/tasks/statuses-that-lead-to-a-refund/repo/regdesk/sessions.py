"""What happens to a whole session."""
from . import refunds
from .office import ask_for_payment
from .statuses import CONFIRMED, OFFERED, SAT, TAKES_PLACE, TRANSFERRED, WAITLISTED


def offer_places(store, settings, session):
    """Gives places that have become free to those who wait longest."""
    left = store.places_left(session, TAKES_PLACE)
    for registration in store.where(session, WAITLISTED)[:max(left, 0)]:
        ask_for_payment(store, settings, registration, OFFERED, "a place is free")


def cancel(store, session):
    """The session doesn't take place. Everybody can choose another day or the money."""
    for registration in store.where(session, CONFIRMED):
        store.move(registration, TRANSFERRED, "session cancelled")


def declare_void(store, session):
    """An exam that went so wrong that it can't be marked, a fire alarm in the listening part for instance."""
    for registration in store.where(session, SAT):
        if not refunds.start(store, registration, "exam void"):
            store.move(registration, TRANSFERRED, "exam void")
