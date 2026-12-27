"""Which parcel an order goes in, and what the carrier charges for it. Amounts are in cents."""
from dataclasses import dataclass

# (up to this weight in grams, zone A, zone B, zone C)
RATES = (
    (1000, 420, 610, 980),
    (3000, 540, 790, 1390),
    (5000, 690, 990, 1840),
    (10000, 910, 1380, 2650),
    (20000, 1290, 1990, 3980),
    (31500, 1690, 2690, 5450),
)
ZONES = {"A": 1, "B": 2, "C": 3}
WRAPPING_GRAMS = 180
LONG_ITEMS = ("POLE", "SKI", "MAT")  # shelves whose items don't fit the usual carton
LONG_SURCHARGE = 350
GAS = "GAS"


class NoParcel(Exception):
    """The order can't go by parcel: too heavy, or gas to a zone that the carrier flies to."""


@dataclass(frozen=True)
class Parcel:
    grams: int
    zone: str
    cents: int
    label: str


def weight(lines, items):
    """`items` maps SKUs to catalogue items. A kit weighs what the catalogue says for the kit."""
    return WRAPPING_GRAMS + sum(items[line.sku].weight_grams * line.quantity for line in lines)


def parcel_for(lines, items, zone):
    grams = weight(lines, items)
    has_gas = any(GAS in line.sku.split("-") for line in lines)
    if has_gas and zone == "C":
        raise NoParcel("gas doesn't fly")
    for limit, *prices in RATES:
        if grams <= limit:
            cents = prices[ZONES[zone] - 1]
            break
    else:
        raise NoParcel(f"{grams} g is too heavy for a parcel")
    is_long = any(group in LONG_ITEMS for line in lines for group in line.sku.split("-"))
    if is_long:
        cents += LONG_SURCHARGE
    label = "LIMITED QUANTITY" if has_gas else "LONG" if is_long else "STANDARD"
    return Parcel(grams, zone, cents, label)
