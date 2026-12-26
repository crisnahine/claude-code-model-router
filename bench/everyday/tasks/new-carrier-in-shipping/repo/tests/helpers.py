"""Shipments for the tests, with as little to write as possible."""
from datetime import date

from packroom.parcels import Parcel, Shipment

NOVEMBER = date(2026, 11, 19)


def parcel(kilos, sides=(30, 20, 10)):
    """A parcel of `kilos`, a string such as "4.2", with its sides in cm."""
    whole, _, rest = kilos.partition(".")
    return Parcel(int(whole) * 1000 + int((rest + "000")[:3]), *sides)


def shipment(country, postcode, *parcels, day=NOVEMBER, options=(), contents=(), value="0"):
    return Shipment(ship_date=day, country=country, postcode=postcode, parcels=parcels or (parcel("1"),),
                    options=frozenset(options), contents=frozenset(contents), value_cents=int(value) * 100)


def lines(quote):
    """The lines of a quote as a dict of cents, which is how the tests write them down."""
    return {line.code: line.cents for line in quote.lines}
