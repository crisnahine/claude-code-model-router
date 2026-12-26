"""Prices in cents. docs/bookings.md has the table."""

SLOTS = {
    "early swim": (480, 310), "lunch swim": (480, 310), "evening swim": (480, 310), "weekend swim": (560, 360),
    "warm water": (650, 490), "lessons": (900, 900), "parents and babies": (900, 900), "schools": (0, 0), "training": (0, 0),
}
PASS = (4100, 2650)


def is_reduced(born, year):
    """Whoever turns 15 or less, or 66 or more, in that year."""
    return year - born <= 15 or year - born >= 66


def of_slot(kind, born, year):
    full, reduced = SLOTS[kind]
    return reduced if is_reduced(born, year) else full


def of_pass(born, year):
    full, reduced = PASS
    return reduced if is_reduced(born, year) else full
