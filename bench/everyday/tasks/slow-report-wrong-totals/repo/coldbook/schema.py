"""The tables of the store: their columns, and which of them have an index. docs/store.md has the same in words."""

TEXT, NUMBER = "text", "number"

TABLES = {
    "customers": ({"id": TEXT, "name": TEXT, "currency": TEXT, "payer": TEXT, "since": TEXT, "town": TEXT},
                  ("payer",)),
    "stays": ({"id": TEXT, "lot": TEXT, "customer": TEXT, "site": TEXT, "class": TEXT, "positions": NUMBER,
               "arrived": TEXT, "left": TEXT}, ("arrived", "left", "customer", "lot")),
    "moves": ({"id": TEXT, "day": TEXT, "site": TEXT, "door": NUMBER, "customer": TEXT, "kind": TEXT,
               "pallets": NUMBER, "by": TEXT}, ("day", "customer")),
    "jobs": ({"id": TEXT, "day": TEXT, "site": TEXT, "customer": TEXT, "service": TEXT, "quantity": NUMBER,
              "note": TEXT}, ("day", "customer")),
    "services": ({"id": TEXT, "name": TEXT, "unit": TEXT, "pence": NUMBER, "minimum": NUMBER}, ()),
    "rates": ({"id": TEXT, "kind": TEXT, "code": TEXT, "customer": TEXT, "from": TEXT, "pence": NUMBER},
              ("customer", "kind")),
    "fx": ({"id": TEXT, "currency": TEXT, "day": TEXT, "rate": TEXT}, ("day", "currency")),
    "credits": ({"id": TEXT, "customer": TEXT, "month": TEXT, "kind": TEXT, "of": TEXT, "percent": NUMBER,
                 "amount": NUMBER, "reason": TEXT}, ("month", "customer")),
    "readings": ({"id": TEXT, "at": TEXT, "site": TEXT, "chamber": TEXT, "tenths": NUMBER}, ("at",)),
    "chambers": ({"id": TEXT, "site": TEXT, "class": TEXT, "places": NUMBER, "warmest": NUMBER, "coldest": NUMBER},
                 ("site",)),
    "audit": ({"id": TEXT, "at": TEXT, "by": TEXT, "table": TEXT, "row": TEXT, "before": TEXT, "after": TEXT},
              ("at", "row")),
}


def columns(table):
    return TABLES[table][0]


def indexes(table):
    """`id` counts as an index in every table."""
    return ("id",) + TABLES[table][1]
