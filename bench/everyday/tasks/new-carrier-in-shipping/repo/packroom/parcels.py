"""What we send: a parcel, and a shipment of one or more parcels to one address."""
from dataclasses import dataclass
from datetime import date
from typing import FrozenSet, Tuple

OPTIONS = frozenset({"signature", "saturday", "insurance"})
CONTENTS = frozenset({"battery", "battery-installed", "aerosol", "liquid"})


@dataclass(frozen=True)
class Parcel:
    """The three sides can come in any order."""
    weight_g: int
    length_cm: int
    width_cm: int
    height_cm: int

    def __post_init__(self):
        if min(self.weight_g, self.length_cm, self.width_cm, self.height_cm) <= 0:
            raise ValueError("a parcel has a weight and three sides, all above zero")

    @property
    def sides(self):
        """The sides from the longest to the shortest."""
        return tuple(sorted((self.length_cm, self.width_cm, self.height_cm), reverse=True))

    @property
    def longest_cm(self):
        return self.sides[0]

    @property
    def girth_cm(self):
        """Once along the longest side and once around the parcel, as carriers measure it."""
        longest, middle, shortest = self.sides
        return longest + 2 * (middle + shortest)

    def volumetric_g(self, divisor):
        """The volumetric weight for a card that divides cubic centimetres by `divisor` to get kilograms. A fraction of a
        gram counts as a gram."""
        volume = self.length_cm * self.width_cm * self.height_cm
        return -(-volume * 1000 // divisor)


@dataclass(frozen=True)
class Shipment:
    """`ship_date` is the day on which the carrier collects it, `value_cents` what the goods are worth."""
    ship_date: date
    country: str
    postcode: str
    parcels: Tuple[Parcel, ...]
    options: FrozenSet[str] = frozenset()
    contents: FrozenSet[str] = frozenset()
    value_cents: int = 0

    def __post_init__(self):
        if not self.parcels:
            raise ValueError("a shipment has at least one parcel")
        for name, given, known in (("option", self.options, OPTIONS), ("contents", self.contents, CONTENTS)):
            unknown = sorted(set(given) - known)
            if unknown:
                raise ValueError(f"unknown {name}: {', '.join(unknown)}")

    @property
    def weight_g(self):
        return sum(parcel.weight_g for parcel in self.parcels)
