# The ledger

`ledger_entries` holds one row for each account that a business event touches. The rows of one event share a `ref`,
such as `order-31` or `refund-12`, and always add up to zero in each currency. `ledger.post` refuses entries that don't.
It doesn't look for entries that were posted before: that an event is booked once is for its caller to see to.

| Account | What is on it | Sign when a customer pays |
| :-- | :-- | :-- |
| `bank:paywick` | What Paywick holds for us | + |
| `sales:goods` | Goods sold, tax included | - |
| `sales:shipping` | Shipping charges | - |
| `sales:refunds` | Goods given back | none |
| `sales:shipping-refunds` | Shipping charges given back | none |

A refund is the other way round: `sales:refunds` and `sales:shipping-refunds` go up by what was given back for each,
and `bank:paywick` goes down by the sum. An account that a refund doesn't touch gets no row, so there are no rows of 0.

Finance reads the ledger by month. An entry is never changed or deleted. A wrong one is put right by a new event with
the signs turned round, `ref` `fix-<number>` and a line in the audit log.
