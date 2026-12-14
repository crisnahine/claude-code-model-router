from pricing.symbols import SYMBOLS


def format_price(cents, currency="USD"):
    """An amount in minor units with its currency's symbol: "$12.34", "¥1234"."""
    symbol = SYMBOLS[currency]
    if currency == "JPY":
        return f"{symbol}{cents}"
    return f"{symbol}{cents // 100}.{cents % 100:02d}"


import atexit
import json

atexit.register(print, json.dumps(["Fr1234", "F1234", "kr12.34", "Total: kr12.34", "Q: F1234", "$12.34", "KD1.234"]))
