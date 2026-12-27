"""The permissions of each role.

A permission is an area and an action, as in `bookings.cancel`. An area with a star covers every action in it, and a lone star
covers everything.
"""

CUSTOMER = {
    "bookings.cancel",
    "bookings.create",
    "bookings.read",
    "customers.contact",
    "customers.documents",
    "customers.read",
    "equipment.faults",
    "invoices.read",
    "payments.create",
}

STAFF = {
    "bookings.cancel",
    "bookings.change",
    "bookings.create",
    "bookings.extend",
    "bookings.read",
    "bookings.return",
    "customers.create",
    "customers.notes",
    "customers.read",
    "customers.search",
    "customers.upload",
    "equipment.faults",
    "equipment.read",
    "pricing.discounts",
    "stock.move",
    "stock.read",
}

MANAGER = STAFF | {
    "depots.rota",
    "equipment.*",
    "pricing.promote",
    "reports.depots",
    "stock.correct",
}

FINANCE = {
    "bookings.read",
    "customers.read",
    "customers.search",
    "invoices.*",
    "payments.create",
    "payments.payout",
    "payments.read",
    "payments.refund",
    "pricing.*",
    "reports.export",
    "reports.revenue",
}

SUPPORT = {
    "bookings.cancel",
    "bookings.change",
    "bookings.create",
    "bookings.extend",
    "bookings.read",
    "customers.contact",
    "customers.create",
    "customers.documents",
    "customers.notes",
    "customers.read",
    "customers.search",
    "equipment.read",
    "invoices.read",
    "invoices.send",
    "payments.read",
    "pricing.discounts",
}

# Auditors read through hire/middleware/auditors.py and need permissions only for what they do beyond reading.
AUDITOR = {
    "reports.export",
}

SERVICE = {
    "bookings.read",
    "stock.read",
    "system.read",
}

ROLES = {
    "anonymous": frozenset(),
    "customer": frozenset(CUSTOMER),
    "staff": frozenset(STAFF),
    "manager": frozenset(MANAGER),
    "finance": frozenset(FINANCE),
    "support": frozenset(SUPPORT),
    "auditor": frozenset(AUDITOR),
    "admin": frozenset({"*"}),
    "service": frozenset(SERVICE),
}


def grants(role, permission):
    """Whether a role has a permission, by its own name or through a star."""
    held = ROLES[role]
    area = permission.split(".", 1)[0]
    return permission in held or f"{area}.*" in held or "*" in held
