# The tables

Rows are rounded, as counted in October 2026. **Kind** is `reference` for the small lists that change a few times a year
and that the office keeps by hand, and `working` for everything else.

| Table | Kind | Rows | What a row is |
| :-- | :-- | --: | :-- |
| `depots` | reference | 14 | A yard that machines leave from and come back to. |
| `asset_models` | reference | 620 | A make and model that we hire out, with its standard daily rate. |
| `rate_bands` | reference | 1,900 | The daily rate of a model from a number of days up. |
| `vehicles` | reference | 85 | A truck or a van of ours. |
| `users` | working | 1,300 | Anyone who can sign in, former colleagues too. |
| `sessions` | working | 9,000 | A signed-in browser. |
| `customers` | working | 48,000 | A firm or a person with an account at one of our two companies. |
| `contacts` | working | 91,000 | Somebody who works for a customer. |
| `sites` | working | 122,000 | A place we deliver to. |
| `assets` | working | 37,000 | One machine, with its serial number. |
| `bookings` | working | 910,000 | One hire of one or more machines. |
| `booking_lines` | working | 2,300,000 | One machine, or one model that still has no machine, on a booking. |
| `drivers` | working | 2,600 | Our own drivers and those of the agencies. |
| `runs` | working | 160,000 | What one driver does in one vehicle on one day. |
| `deliveries` | working | 1,700,000 | One drop or one collection for a booking. |
| `inspections` | working | 410,000 | A safety check of one machine. |
| `faults` | working | 230,000 | Something wrong with a machine, as reported. |
| `workshop_jobs` | working | 195,000 | Work by a mechanic, for a fault or for a planned service. |
| `invoices` | working | 880,000 | One invoice. |
| `invoice_lines` | working | 2,900,000 | One line of an invoice. |
| `payments` | working | 860,000 | Money that came in, with or without an invoice that it belongs to. |
| `audit_log` | working | 31,000,000 | Who changed what, and when. |
| `outbox` | working | 640,000 | A mail or text message, sent or still to send. |

## Statuses

- **Asset**: `in`, `out`, `workshop`, `retired`. A retired machine also has a `retired_on`, but only since 2022: for the
  older ones that day is unknown and empty.
- **Booking**: `new`, `confirmed`, `out`, `returned`, `closed`, `cancelled`.
- **Fault**: `new`, `accepted`, `rejected`, `fixed`. A fault that is `rejected` or `fixed` has a `closed_at`.
- **Invoice**: `draft`, `issued`, `overdue`, `paid`, `written_off`. The nightly run turns `issued` into `overdue`.
