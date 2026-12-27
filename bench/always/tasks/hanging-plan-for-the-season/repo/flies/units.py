"""Weights are whole grams in the program, and kilograms in some of the files."""
from decimal import Decimal


def grams(kilograms):
    """86.5 or "86.5" as 86500."""
    return int(Decimal(str(kilograms)) * 1000)


def in_kilograms(weight):
    """86500 as "86.5 kg", with no more decimals than it needs."""
    text = f"{Decimal(weight) / 1000:f}"
    return (text.rstrip("0").rstrip(".") if "." in text else text) + " kg"
