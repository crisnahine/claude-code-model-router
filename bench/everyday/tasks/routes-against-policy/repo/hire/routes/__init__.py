"""Every route of the API, by area."""
from hire.routes import (audit, auth, bookings, customers, depots, equipment, invoices, keys, payments, pricing, reports,
                         stock, system, users)

GROUPS = [module.group for module in (system, auth, customers, bookings, equipment, stock, depots, pricing, invoices,
                                      payments, reports, users, keys, audit)]
