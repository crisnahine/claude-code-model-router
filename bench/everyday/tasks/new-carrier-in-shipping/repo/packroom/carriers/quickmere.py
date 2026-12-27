"""Quickmere, the courier for the Netherlands and Belgium. Rate card: docs/rate-cards/quickmere-2026.md."""
from datetime import date

from packroom.carriers.base import Carrier, Line, by_weight

PRICES = [(3_000, 520), (10_000, 680), (23_000, 990)]  # per parcel by the weight on the scale, up to and including
BELGIUM = 175  # more for each parcel
SIGNATURE = 95
SATURDAY = 250


class Quickmere(Carrier):
    code = "quickmere"
    name = "Quickmere"
    valid_from = date(2026, 3, 1)
    valid_until = date(2027, 2, 28)
    countries = frozenset({"NL", "BE"})
    options = frozenset({"signature", "saturday"})
    refused_contents = frozenset({"aerosol"})
    max_weight_g = 23_000
    max_side_cm = 100
    number_pattern = r"QM[A-Z]{2}\d{8}"
    tracking_url = "https://quickmere.example/where/{number}"

    def takes_option(self, option, country):
        if option == "saturday" and country != "NL":
            return False
        return super().takes_option(option, country)

    def lines(self, shipment):
        freight = sum(by_weight(PRICES, parcel.weight_g) for parcel in shipment.parcels)
        if shipment.country == "BE":
            freight += BELGIUM * len(shipment.parcels)
        lines = [Line("freight", freight)]
        if "signature" in shipment.options:
            lines.append(Line("signature", SIGNATURE * len(shipment.parcels)))
        if "saturday" in shipment.options:
            lines.append(Line("saturday", SATURDAY))
        return lines
