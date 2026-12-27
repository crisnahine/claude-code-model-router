"""What all carriers share: their limits, and why one refuses a shipment."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    """One line of a quote. docs/quotes.md has the codes."""
    code: str
    cents: int


class Carrier:
    """One carrier with its rate card. A subclass sets the limits below and works out the price in `lines`."""

    code = ""
    name = ""
    valid_from = None       # the first and the last day of the rate card; no last day is None
    valid_until = None
    countries = frozenset()
    options = frozenset()   # what can be booked with it
    refused_contents = frozenset()
    max_weight_g = 0        # of one parcel, as the scale shows it
    max_side_cm = 0
    max_girth_cm = None     # the longest side and the way around, Parcel.girth_cm
    max_insured_cents = None
    number_pattern = ""     # of its parcel numbers, without blanks and in capitals
    tracking_url = ""       # with {number} in it

    def takes_option(self, option, country):
        return option in self.options

    def weight_limit_g(self, country):
        return self.max_weight_g

    def refusal(self, shipment):
        """The reason why this carrier doesn't take the shipment, or None. The first that applies, in the order of
        docs/quotes.md."""
        day, country = shipment.ship_date, shipment.country
        if day < self.valid_from or (self.valid_until is not None and day > self.valid_until):
            return "date"
        if country not in self.countries:
            return "country"
        if not all(self.takes_option(option, country) for option in shipment.options):
            return "option"
        if shipment.contents & self.refused_contents:
            return "contents"
        if any(parcel.weight_g > self.weight_limit_g(country) for parcel in shipment.parcels):
            return "weight"
        for parcel in shipment.parcels:
            if parcel.longest_cm > self.max_side_cm:
                return "size"
            if self.max_girth_cm is not None and parcel.girth_cm > self.max_girth_cm:
                return "size"
        if "insurance" in shipment.options and shipment.value_cents > self.max_insured_cents:
            return "value"
        return None

    def lines(self, shipment):
        """The lines of the quote for a shipment that `refusal` lets through. Lines of 0 cents may be among them."""
        raise NotImplementedError


def by_weight(table, grams):
    """The price of the first row of `table` whose weight in grams isn't exceeded, or None above the last row."""
    for limit, price in table:
        if grams <= limit:
            return price
    return None
