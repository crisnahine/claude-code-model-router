"""Halvorden Freight, for frames, pallets and all that is heavy. Rate card: docs/rate-cards/halvorden-2026.md."""
from datetime import date

from packroom import fuel, money, remote
from packroom.carriers.base import Carrier, Line

PER_10_KG = {"NL": 215, "BE": 240, "LU": 295, "DE": 270}  # for every 10 kg begun of the whole shipment
LEAST = {"NL": 2850, "BE": 3100, "LU": 3900, "DE": 3450}
DIVISOR = 3000
REMOTE = 4200
LONG_FROM_CM, LONG = 240, 1850


class Halvorden(Carrier):
    code = "halvorden"
    name = "Halvorden Freight"
    valid_from = date(2026, 9, 1)
    countries = frozenset(PER_10_KG)
    options = frozenset({"signature"})  # always asked for on delivery, at no charge
    refused_contents = frozenset({"battery"})
    max_weight_g = 400_000
    max_side_cm = 300
    number_pattern = r"\d{4}HF\d{6}"
    tracking_url = "https://portal.halvorden.example/shipment/{number}"

    def lines(self, shipment):
        country = shipment.country
        grams = max(shipment.weight_g, sum(parcel.volumetric_g(DIVISOR) for parcel in shipment.parcels))
        freight = max(LEAST[country], -(-grams // 10_000) * PER_10_KG[country])
        lines = [Line("freight", freight)]
        if remote.is_remote(self.code, country, shipment.postcode):
            lines.append(Line("remote", REMOTE))
        long_ones = sum(parcel.longest_cm > LONG_FROM_CM for parcel in shipment.parcels)
        lines.append(Line("bulky", LONG * long_ones))
        lines.append(Line("fuel", money.percent(freight, fuel.rate(self.code, shipment.ship_date))))
        return lines
