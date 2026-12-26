"""A small store for the tests: three customers, two sites and a quiet November."""
from coldbook.backends import MemoryBackend
from coldbook.store import Store

CUSTOMERS = [
    {"id": "C001", "name": "Aldermoor Fisheries", "currency": "GBP", "payer": None, "since": "2025-03-10", "town": "Saltmere"},
    {"id": "C002", "name": "Brannagh Dairies", "currency": "EUR", "payer": None, "since": "2025-06-02", "town": "Ballinore"},
    {"id": "C003", "name": "Aldermoor Smokehouse", "currency": "GBP", "payer": "C001", "since": "2026-01-19", "town": "Saltmere"},
]
SERVICES = [
    {"id": "label", "name": "Labels", "unit": "label", "pence": 12, "minimum": 600},
    {"id": "wrap", "name": "Wrapping", "unit": "pallet", "pence": 340, "minimum": 340},
]
RATES = [
    {"id": "R001", "kind": "storage", "code": "chill", "customer": "*", "from": "2025-01-01", "pence": 48},
    {"id": "R002", "kind": "storage", "code": "frozen", "customer": "*", "from": "2025-01-01", "pence": 55},
    {"id": "R003", "kind": "move", "code": "in", "customer": "*", "from": "2025-01-01", "pence": 310},
    {"id": "R004", "kind": "move", "code": "out", "customer": "*", "from": "2025-01-01", "pence": 290},
    {"id": "R005", "kind": "storage", "code": "frozen", "customer": "C002", "from": "2026-02-01", "pence": 50},
    {"id": "R006", "kind": "storage", "code": "chill", "customer": "C001", "from": "2026-02-01", "pence": 44},
    {"id": "R007", "kind": "storage", "code": "chill", "customer": "C001", "from": "2026-06-01", "pence": None},
]
STAYS = [
    {"id": "S001", "lot": "Q-1", "customer": "C001", "site": "HAR", "class": "chill", "positions": 1,
     "arrived": "2026-11-03", "left": "2026-11-05"},
    {"id": "S002", "lot": "Q-2", "customer": "C002", "site": "SAL", "class": "frozen", "positions": 2,
     "arrived": "2026-10-20", "left": "2026-11-11"},
    {"id": "S003", "lot": "Q-3", "customer": "C003", "site": "HAR", "class": "frozen", "positions": 1,
     "arrived": "2026-11-28", "left": "9999-12-31"},
    {"id": "S004", "lot": "Q-4", "customer": "C001", "site": "HAR", "class": "chill", "positions": 1,
     "arrived": "2026-11-09", "left": "2026-11-09"},
]
MOVES = [
    {"id": "M001", "day": "2026-11-03", "site": "HAR", "door": 2, "customer": "C001", "kind": "in", "pallets": 4, "by": "rk"},
    {"id": "M002", "day": "2026-11-05", "site": "HAR", "door": 1, "customer": "C001", "kind": "out", "pallets": 4, "by": "jo"},
    {"id": "M003", "day": "2026-11-11", "site": "SAL", "door": 1, "customer": "C002", "kind": "out", "pallets": 10, "by": "pf"},
    {"id": "M004", "day": "2026-12-01", "site": "HAR", "door": 1, "customer": "C001", "kind": "in", "pallets": 9, "by": "rk"},
    {"id": "M005", "day": "2026-11-03", "site": "HAR", "door": 2, "customer": "C003", "kind": "in", "pallets": 1, "by": "rk"},
]
JOBS = [
    {"id": "J001", "day": "2026-11-04", "site": "HAR", "customer": "C003", "service": "label", "quantity": 20, "note": None},
    {"id": "J002", "day": "2026-11-11", "site": "SAL", "customer": "C002", "service": "wrap", "quantity": 3, "note": "blue film"},
]
FX = [{"id": f"{currency}:{day}", "currency": currency, "day": day, "rate": rate}
      for day, eur, dkk in (("2026-10-30", "1.1500", "8.5800"), ("2026-11-02", "1.1520", "8.5940"),
                            ("2026-11-11", "1.1600", "8.6550"), ("2026-11-12", "1.1580", "8.6400"))
      for currency, rate in (("EUR", eur), ("DKK", dkk))]
CREDITS = [
    {"id": "K001", "customer": "C002", "month": "2026-11", "kind": "share", "of": "J002", "percent": 50, "amount": None,
     "reason": "film torn"},
    {"id": "K002", "customer": "C003", "month": "2026-11", "kind": "sum", "of": None, "percent": None, "amount": 250,
     "reason": "202609-C001"},
]
CHAMBERS = [
    {"id": "HAR-1", "site": "HAR", "class": "chill", "places": 40, "warmest": 40, "coldest": 5},
    {"id": "HAR-2", "site": "HAR", "class": "frozen", "places": 60, "warmest": -180, "coldest": -240},
    {"id": "SAL-1", "site": "SAL", "class": "frozen", "places": 80, "warmest": -180, "coldest": -240},
]


def backend():
    return MemoryBackend({"customers": CUSTOMERS, "services": SERVICES, "rates": RATES, "stays": STAYS, "moves": MOVES,
                          "jobs": JOBS, "fx": FX, "credits": CREDITS, "chambers": CHAMBERS})


def store():
    return Store(backend())
