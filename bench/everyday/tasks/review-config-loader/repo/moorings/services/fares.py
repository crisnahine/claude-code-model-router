"""What a trip costs. All amounts are Decimals in the currency of the configuration."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Tuple

# (up to this many sea miles, price for one adult)
BANDS = ((Decimal("4"), Decimal("58")), (Decimal("9"), Decimal("92")), (Decimal("18"), Decimal("149")),
         (Decimal("30"), Decimal("214")))
FARTHER = Decimal("7.10")  # for each mile beyond the last band
WHOLE = Decimal("1")


@dataclass(frozen=True)
class Trip:
    miles: Decimal
    adults: int = 0
    children: int = 0
    seniors: int = 0
    islanders: int = 0
    vehicle_metres: Decimal = Decimal("0")
    vehicle_height: Decimal = Decimal("0")
    is_return: bool = False


def adult_price(miles):
    for limit, price in BANDS:
        if miles <= limit:
            return price
    limit, price = BANDS[-1]
    return price + (miles - limit) * FARTHER


def lines(trip, config) -> Tuple[Tuple[str, Decimal], ...]:
    """(what for, amount) for each kind of passenger and for the vehicle."""
    one = adult_price(trip.miles)
    out = []
    if trip.adults:
        out.append(("adults", one * trip.adults))
    for kind, count in (("child", trip.children), ("senior", trip.seniors), ("islander", trip.islanders)):
        if count:
            out.append((kind, one * config.get_decimal(f"booking.discounts.{kind}") * count))
    if trip.vehicle_metres:
        out.append(("vehicle", vehicle_price(trip, config)))
    if trip.is_return:
        share = config.get_decimal("booking.discounts.return_trip")
        out = [(what, amount * 2 * share) for what, amount in out]
    return tuple((what, amount.quantize(WHOLE, ROUND_HALF_UP)) for what, amount in out)


def vehicle_price(trip, config):
    """By the metre. A tall vehicle can stand in three lanes only, so it pays half as much again."""
    if trip.vehicle_metres > config.get_decimal("booking.vehicles.max_length"):
        raise ValueError("this vehicle is too long for the deck")
    if trip.vehicle_height > config.get_decimal("booking.vehicles.max_height"):
        raise ValueError("this vehicle is too tall for the deck")
    price = trip.vehicle_metres * config.get_decimal("booking.vehicles.lane_metre")
    if trip.vehicle_height > config.get_decimal("booking.vehicles.tall_from"):
        price *= Decimal("1.5")
    return price


def total(trip, config):
    return sum((amount for _, amount in lines(trip, config)), Decimal(0))
