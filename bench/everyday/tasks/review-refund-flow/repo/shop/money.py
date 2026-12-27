"""Amounts: whole minor units in an int, next to a currency (docs/conventions.md)."""

SYMBOLS = {"EUR": "\u20ac", "GBP": "\u00a3"}


def share(total, part, whole):
    """`part` of `whole` equal shares of `total`, rounded down."""
    if whole <= 0 or not 0 <= part <= whole:
        raise ValueError(f"no share of {part} in {whole}")
    return total * part // whole


def spread(total, weights):
    """`total` over the weights, in whole units that add up to it. The first ones get what is left over."""
    whole = sum(weights)
    if whole == 0:
        return [0 for _ in weights]
    parts = [total * weight // whole for weight in weights]
    for i in range(total - sum(parts)):
        parts[i] += 1
    return parts


def format_amount(amount, currency):
    sign = "-" if amount < 0 else ""
    major, minor = divmod(abs(amount), 100)
    return f"{sign}{SYMBOLS[currency]}{major:,}.{minor:02d}"


def parse_amount(text):
    """The minor units of an amount that a person typed: '12', '12.5' or '12.50'."""
    major, _, minor = text.strip().partition(".")
    if not major.isdigit() or not (minor.isdigit() or minor == "") or len(minor) > 2:
        raise ValueError(f"not an amount: {text!r}")
    return int(major) * 100 + int(minor.ljust(2, "0"))
