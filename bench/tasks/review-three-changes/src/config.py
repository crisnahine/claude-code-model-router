"""Numbers the service shares. Every time is milliseconds, every amount whole cents."""

MAX_PER_LINE = 100        # units of one sku in one order line
MAX_LINES_PER_ORDER = 20
LOW_STOCK = 5             # at or below this many available, the listing says "low"
#<<1
RESERVE_TTL = 15 * 60 * 1000       # how long an order's reservation holds the stock
BACKORDER_CUTOFF = 36 * 60 * 60    # a backorder is refused when the supplier's shipment leaves within this long
#>>
#<<3
TAX_RATE_BP = 825                  # sales tax in basis points
RESTOCK_FEE_BP = 1500              # restocking fee kept on a return, in basis points of the goods
PAY_TERMS = 30 * 24 * 60 * 60 * 1000
LATE_FEE = 2500                    # added once to an invoice that is overdue
#>>
