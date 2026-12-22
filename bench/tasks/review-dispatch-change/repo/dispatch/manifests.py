"""The list of parcels a depot sends out."""

ORDERS = []


def orders_for(tenant):
    return [o for o in ORDERS if o["tenant"] == tenant]


def build(tenant):
    rows = orders_for(tenant)
    return {"tenant": tenant, "count": len(rows), "orders": rows}
