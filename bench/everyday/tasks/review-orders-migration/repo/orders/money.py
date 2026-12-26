"""Amounts of money (docs/money.md)."""
from decimal import Decimal

EXPONENTS = {
    "EUR": 2, "GBP": 2, "SEK": 2, "DKK": 2, "PLN": 2, "CHF": 2, "USD": 2,
    "JPY": 0, "ISK": 0,
    "KWD": 3, "BHD": 3,
}


def exponent(currency: str) -> int:
    try:
        return EXPONENTS[currency]
    except KeyError:
        raise ValueError(f"unknown currency {currency!r}") from None


def to_minor(amount: Decimal, currency: str) -> int:
    """19.95 EUR is 1995, 2400 JPY is 2400, 4.5 KWD is 4500."""
    scaled = Decimal(amount).scaleb(exponent(currency))
    if scaled != scaled.to_integral_value():
        raise ValueError(f"{amount} has more decimals than {currency} allows")
    return int(scaled)


def from_minor(minor: int, currency: str) -> Decimal:
    return Decimal(minor).scaleb(-exponent(currency))


def show(minor: int, currency: str) -> str:
    """The amount with the currency's number of decimals: "19.95", "2400", "4.500"."""
    return f"{from_minor(minor, currency):.{exponent(currency)}f}"
