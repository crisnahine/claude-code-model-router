"""The carriers we have an agreement with, by code."""
from packroom.carriers.base import Carrier, Line
from packroom.carriers.halvorden import Halvorden
from packroom.carriers.ostrevin import Ostrevin
from packroom.carriers.quickmere import Quickmere
from packroom.carriers.tarnfleet import Tarnfleet

CARRIERS = {carrier.code: carrier for carrier in (Halvorden(), Ostrevin(), Quickmere(), Tarnfleet())}

__all__ = ["CARRIERS", "Carrier", "Line", "get"]


def get(code):
    try:
        return CARRIERS[code]
    except KeyError:
        raise LookupError(f"no carrier {code!r}, we have {', '.join(sorted(CARRIERS))}") from None
