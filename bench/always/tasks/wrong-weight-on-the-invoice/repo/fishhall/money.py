"""Cents and weights. Amounts are whole cents, weights whole units of 100 g."""


def half_up(top, bottom):
    """top / bottom as a whole number, a half goes up. For amounts that aren't negative."""
    return (2 * top + bottom) // (2 * bottom)


def price_of(weight, price):
    """The price of a weight at so many cents per kg."""
    return half_up(weight * price, 10)


def euros(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100:,}.{abs(cents) % 100:02}"


def kilos(weight):
    return f"{weight // 10:,}.{weight % 10} kg"
