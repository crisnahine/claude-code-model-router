"""Arithmetic on amounts in cents."""


def apply_percent(amount, percent):
    """`percent` percent of `amount`, rounded down."""
    return amount * percent // 100
