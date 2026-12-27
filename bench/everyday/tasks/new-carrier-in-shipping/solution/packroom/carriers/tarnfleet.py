"""Tarnfleet, for parcels all over the west of Europe from 2027. Rate card: docs/rate-cards/tarnfleet-2027.md."""
from datetime import date

from packroom import fuel, money, remote
from packroom.carriers.base import Carrier, Line, by_weight

ZONES = {"NL": "A", "BE": "A", "LU": "A", "DE": "B", "DK": "B", "FR": "C", "AT": "C"}
PRICES = {  # per parcel by the chargeable weight, up to and including
    "A": [(2_000, 485), (5_000, 560), (10_000, 695), (20_000, 980), (31_500, 1425)],
    "B": [(2_000, 690), (5_000, 785), (10_000, 970), (20_000, 1360), (31_500, 1995)],
    "C": [(2_000, 895), (5_000, 1040), (10_000, 1315), (20_000, 1890), (31_500, 2740)],
}
LAST_ROW_G = 31_500
ABOVE = {"A": 65, "B": 85, "C": 110}  # for each kilogram begun above the last row
LUXEMBOURG_ZONE_B_FROM_G = 10_000  # above this weight
DIVISOR, VOLUME_FROM_CM = 4000, 60  # the volume counts for parcels with a longer side alone
OTHER_PARCELS_PERCENT = "90"
REMOTE = 750
BULKY, BULKY_LONGEST_CM, BULKY_SECOND_CM = 1100, 120, 60
SIGNATURE = 135
SATURDAY = 390
INSURED_FREE, INSURANCE_PERCENT, INSURANCE_LEAST = 25_000, "0.7", 200


class Tarnfleet(Carrier):
    code = "tarnfleet"
    name = "Tarnfleet"
    valid_from = date(2027, 1, 11)
    countries = frozenset(ZONES)
    options = frozenset({"signature", "saturday", "insurance"})
    refused_contents = frozenset({"battery", "aerosol"})
    max_weight_g = 31_500
    max_side_cm = 175
    max_girth_cm = 300
    max_insured_cents = 500_000
    number_pattern = r"TF\d{10}"
    tracking_url = "https://track.tarnfleet.example/p/{number}"

    def takes_option(self, option, country):
        if option == "saturday" and country not in ("NL", "BE"):
            return False
        return super().takes_option(option, country)

    def weight_limit_g(self, country):
        return 20_000 if country == "DK" else self.max_weight_g

    def price(self, parcel, country):
        """What the parcel costs by itself."""
        grams = parcel.weight_g
        if parcel.longest_cm > VOLUME_FROM_CM:
            grams = max(grams, parcel.volumetric_g(DIVISOR))
        zone = ZONES[country]
        if country == "LU" and grams > LUXEMBOURG_ZONE_B_FROM_G:
            zone = "B"
        price = by_weight(PRICES[zone], grams)
        if price is None:
            kilos = -(-(grams - LAST_ROW_G) // 1000)
            price = PRICES[zone][-1][1] + kilos * ABOVE[zone]
        return price

    def freight(self, shipment):
        """The dearest parcel in full, and the others at their share."""
        dearest, *others = sorted((self.price(parcel, shipment.country) for parcel in shipment.parcels), reverse=True)
        return dearest + sum(money.percent(price, OTHER_PARCELS_PERCENT) for price in others)

    def lines(self, shipment):
        freight, remote_fee = self.freight(shipment), 0
        if remote.is_remote(self.code, shipment.country, shipment.postcode):
            remote_fee = REMOTE
        bulky = sum(p.sides[0] > BULKY_LONGEST_CM or p.sides[1] > BULKY_SECOND_CM for p in shipment.parcels)
        percent = fuel.rate(self.code, shipment.ship_date)
        lines = [Line("freight", freight), Line("remote", remote_fee), Line("bulky", BULKY * bulky),
                 Line("fuel", money.percent(freight + remote_fee, percent))]
        if "signature" in shipment.options and "insurance" not in shipment.options:
            lines.append(Line("signature", SIGNATURE))
        if "saturday" in shipment.options:
            lines.append(Line("saturday", SATURDAY * len(shipment.parcels)))
        if "insurance" in shipment.options and shipment.value_cents > INSURED_FREE:
            premium = money.percent(shipment.value_cents - INSURED_FREE, INSURANCE_PERCENT)
            lines.append(Line("insurance", max(premium, INSURANCE_LEAST)))
        return lines
