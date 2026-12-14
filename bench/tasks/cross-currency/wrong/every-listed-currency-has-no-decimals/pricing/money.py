from pricing.symbols import DECIMALS, SYMBOLS


def format_price(cents, currency="USD"):
    """An amount in minor units with its currency's symbol: "$12.34", "¥1234"."""
    symbol = SYMBOLS[currency]
    if currency in DECIMALS:
        return f"{symbol}{cents}"
    return f"{symbol}{cents // 100}.{cents % 100:02d}"
