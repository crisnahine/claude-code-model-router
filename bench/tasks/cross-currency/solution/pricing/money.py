from pricing.symbols import DECIMALS, SYMBOLS


def format_price(cents, currency="USD"):
    """An amount in minor units with its currency's symbol: "$12.34", "¥1234"."""
    symbol = SYMBOLS[currency]
    places = DECIMALS.get(currency, 2)
    if places == 0:
        return f"{symbol}{cents}"
    unit = 10 ** places
    return f"{symbol}{cents // unit}.{cents % unit:0{places}d}"
