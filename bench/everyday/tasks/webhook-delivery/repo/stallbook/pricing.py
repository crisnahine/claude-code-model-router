"""What a pitch costs for a day. docs/pricing.md has the rules in words."""
from stallbook import money

METRE_RATE = 650
POWER_CHARGE = 475
CORNER_PERCENT = 15
WEEKEND_PERCENT = 20
FOOD_WASTE_CHARGE = 320
LONG_PITCH_METRES = 6
LONG_PITCH_PERCENT = 10

LEDGER = {"pitch": "4000", "corner": "4010", "weekend": "4020", "long": "4090", "power": "4200", "waste": "4210"}


def lines(pitch, weekday, trade):
    """The lines of a day's price as (text, pence, ledger code). The first is the pitch itself; a line that comes to
    nothing is left out."""
    base = pitch["metres"] * METRE_RATE
    found = [(f"Pitch {pitch['code']}, {pitch['metres']} m", base, LEDGER["pitch"])]
    if pitch["corner"]:
        found.append(("Corner pitch", money.percent(base, CORNER_PERCENT), LEDGER["corner"]))
    if weekday >= 5:
        found.append(("Weekend market", money.percent(base, WEEKEND_PERCENT), LEDGER["weekend"]))
    if pitch["metres"] >= LONG_PITCH_METRES:
        found.append(("Long pitch discount", -money.percent(base, LONG_PITCH_PERCENT), LEDGER["long"]))
    if pitch["power"]:
        found.append(("Power supply", POWER_CHARGE, LEDGER["power"]))
    if trade == "food":
        found.append(("Food waste", FOOD_WASTE_CHARGE, LEDGER["waste"]))
    return [line for line in found if line[1]]


def total(price_lines):
    return sum(amount for _, amount, _ in price_lines)
