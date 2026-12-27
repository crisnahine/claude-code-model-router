"""Bank transfers that come in."""
from . import refunds
from .statuses import CONFIRMED, EXPIRED, OFFERED, PAYMENT_DUE, WITHDRAWN


def received(store, reference, cents):
    """Books a transfer. Returns the registration, or None when somebody at the desk has to look at it."""
    registration = store.by_reference(reference)
    if registration is None:
        return None
    store.change(registration, paid_cents=registration.paid_cents + cents)
    if registration.status in (PAYMENT_DUE, OFFERED):
        store.move(registration, CONFIRMED, "paid")
    elif registration.status in (EXPIRED, WITHDRAWN):
        refunds.start(store, registration, "paid too late")
    else:
        return None
    return registration
