"""Ostrevin, for parcels all over the west of Europe. Rate card: docs/rate-cards/ostrevin-2026.md."""
from datetime import date

from packroom import fuel, money, remote
from packroom.carriers.base import Carrier, Line, by_weight

ZONES = {"NL": 1, "BE": 1, "LU": 1, "DE": 2, "FR": 3, "DK": 3, "AT": 3}
PRICES = {  # per parcel by the chargeable weight, up to and including
    1: [(2_000, 610), (5_000, 695), (10_000, 840), (20_000, 1130), (30_000, 1575)],
    2: [(2_000, 745), (5_000, 860), (10_000, 1090), (20_000, 1520), (30_000, 2085)],
    3: [(2_000, 980), (5_000, 1185), (10_000, 1540), (20_000, 2210), (30_000, 3095)],
}
ABOVE_30_KG = {1: 60, 2: 80, 3: 115}  # for each kilogram begun above 30 kg
DIVISOR = 5000
REMOTE = 980
SIGNATURE = 180
INSURANCE_PERCENT, INSURANCE_LEAST = "0.9", 350


class Ostrevin(Carrier):
    code = "ostrevin"
    name = "Ostrevin"
    valid_from = date(2026, 7, 1)
    valid_until = date(2027, 6, 30)
    countries = frozenset(ZONES)
    options = frozenset({"signature", "insurance"})
    refused_contents = frozenset({"battery", "aerosol"})
    max_weight_g = 30_000
    max_side_cm = 160
    max_girth_cm = 300
    max_insured_cents = 250_000
    number_pattern = r"OV\d{11}"
    tracking_url = "https://www.ostrevin.example/suivi?n={number}"

    def weight_limit_g(self, country):
        return 25_000 if country == "FR" else self.max_weight_g

    def freight(self, parcel, zone):
        grams = max(parcel.weight_g, parcel.volumetric_g(DIVISOR))
        price = by_weight(PRICES[zone], grams)
        if price is None:
            kilos = -(-(grams - 30_000) // 1000)
            price = PRICES[zone][-1][1] + kilos * ABOVE_30_KG[zone]
        return price

    def lines(self, shipment):
        zone, count = ZONES[shipment.country], len(shipment.parcels)
        prices = [self.freight(parcel, zone) for parcel in shipment.parcels]
        percent = fuel.rate(self.code, shipment.ship_date)
        lines = [Line("freight", sum(prices))]
        if remote.is_remote(self.code, shipment.country, shipment.postcode):
            lines.append(Line("remote", REMOTE * count))
        lines.append(Line("fuel", sum(money.percent(price, percent) for price in prices)))
        if "signature" in shipment.options:
            lines.append(Line("signature", SIGNATURE * count))
        if "insurance" in shipment.options:
            premium = money.percent(shipment.value_cents, INSURANCE_PERCENT)
            lines.append(Line("insurance", max(premium, INSURANCE_LEAST)))
        return lines
