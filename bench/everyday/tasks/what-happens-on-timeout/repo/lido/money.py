"""Amounts are whole cents. This is the one place that writes them out."""

SIGNS = {"EUR": "€", "GBP": "£"}


def text(cents: int, currency: str = "EUR", language: str = "en") -> str:
    """1950 -> "€19.50" in English and "€ 19,50" in Dutch."""
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    symbol = SIGNS.get(currency, currency + " ")
    if language == "nl":
        return f"{symbol} {sign}{whole:,}".replace(",", ".") + f",{rest:02d}"
    return f"{sign}{symbol}{whole:,}.{rest:02d}"


def share(total: int, parts: int) -> list:
    """Cut an amount into parts that add up to it. The first ones get the cents that are left over."""
    if parts < 1:
        raise ValueError("an amount needs at least one part")
    each, over = divmod(total, parts)
    return [each + (n < over) for n in range(parts)]
