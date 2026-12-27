"""Money that goes back."""
from .statuses import REFUND_DUE


def start(store, registration, note):
    """Puts a registration on the list for the bank. The fee of a company is on its invoice, so there is nothing to send
    back to the candidate. Says whether it is on the list now."""
    if registration.company:
        return False
    store.move(registration, REFUND_DUE, note)
    return True
