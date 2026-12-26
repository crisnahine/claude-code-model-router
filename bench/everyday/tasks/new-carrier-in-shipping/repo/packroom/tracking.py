"""Whose parcel number is this, and where can one follow it?"""
import re

from packroom import carriers


def normalise(number):
    """As the scanners give it: without blanks, dots and dashes, and in capitals."""
    return re.sub(r"[\s.\-]", "", number).upper()


def find(number):
    """The carrier's code and the link for a parcel number. LookupError when it fits no carrier."""
    plain = normalise(number)
    for code, carrier in carriers.CARRIERS.items():
        if re.fullmatch(carrier.number_pattern, plain):
            return code, carrier.tracking_url.format(number=plain)
    raise LookupError(f"{number!r} is no parcel number of our carriers")
