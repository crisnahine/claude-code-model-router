# API reference

All bodies and answers are JSON. `Authorization: Bearer <token>` carries a session, `Authorization: Key <secret>` an API key.
`docs/access-policy.md` says who may do each operation.

## System

| Operation | Method | Path | What it does |
|---|---|---|---|
| Check health | GET | `/health` | Says whether the API is up and takes changes |
| Read metrics | GET | `/metrics` | Counts for the dashboards |

## Signing in

| Operation | Method | Path | What it does |
|---|---|---|---|
| Sign in | POST | `/v1/auth/login` | Takes `email` and `password`, gives a token |
| Sign out | POST | `/v1/auth/logout` | Ends the session of the token |
| Show my account | GET | `/v1/auth/me` | Who the API thinks you are |

## Customers

| Operation | Method | Path | What it does |
|---|---|---|---|
| Search customers | GET | `/v1/customers` | `q` looks in name, email, phone and address |
| Register a customer | POST | `/v1/customers` | Needs `name`, `email`, `phone`, `address`; `trade` if it's a business |
| Show a customer | GET | `/v1/customers/{customer_id}` | Contact details and open bookings |
| Change contact details | PATCH | `/v1/customers/{customer_id}` | Any of `name`, `email`, `phone`, `address` |
| Erase a customer | DELETE | `/v1/customers/{customer_id}` | Takes the personal data out, keeps bookings and invoices |
| List identity documents | GET | `/v1/customers/{customer_id}/documents` | Kind and number of each document |
| Add an identity document | POST | `/v1/customers/{customer_id}/documents` | `kind` and `number` |
| List notes | GET | `/v1/customers/{customer_id}/notes` | What we wrote down about the customer |
| Add a note | POST | `/v1/customers/{customer_id}/notes` | `text` |

## Bookings

| Operation | Method | Path | What it does |
|---|---|---|---|
| List bookings | GET | `/v1/bookings` | Filters `customer_id`, `status`, `depot_id`; pages with `after` |
| Create a booking | POST | `/v1/bookings` | `item_id`, `start`, `end`; `customer_id` when booking for a customer |
| Show a booking | GET | `/v1/bookings/{booking_id}` | The booking and its item |
| Change a booking | PATCH | `/v1/bookings/{booking_id}` | New `start`, `end` or `item_id`, before it goes out |
| Cancel a booking | POST | `/v1/bookings/{booking_id}/cancel` | Free of charge until the day before |
| Extend a booking | POST | `/v1/bookings/{booking_id}/extend` | A later `end`, also while the item is out |
| Hand out equipment | POST | `/v1/bookings/{booking_id}/checkout` | Needs an identity document on file |
| Take equipment back | POST | `/v1/bookings/{booking_id}/return` | Adds the late fee; `damaged` sends the item to repair |

## Equipment

| Operation | Method | Path | What it does |
|---|---|---|---|
| List equipment | GET | `/v1/equipment` | The catalogue; `q` and `depot_id` narrow it |
| Show an item | GET | `/v1/equipment/{item_id}` | The item and the days on which it's taken |
| Add an item | POST | `/v1/equipment` | `sku`, `name`, `day_rate`, `value`, `depot_id` |
| Retire an item | DELETE | `/v1/equipment/{item_id}` | Takes it out of the catalogue for good |
| Show an item's history | GET | `/v1/equipment/{item_id}/history` | All its bookings and faults |
| Report a fault | POST | `/v1/equipment/{item_id}/faults` | `text`; `unsafe` takes the item off hire |

## Stock

| Operation | Method | Path | What it does |
|---|---|---|---|
| List stock | GET | `/v1/stock` | Every article, by depot |
| Show a depot's stock | GET | `/v1/stock/{depot_id}` | One depot |
| Correct a count | PUT | `/v1/stock/{depot_id}/{sku}` | `count` and `reason` |
| Move stock between depots | POST | `/v1/stock/transfers` | `sku`, `count`, `from`, `to` |
| Book sales from the tills | POST | `/v1/stock/sync` | `sold`, a list of `depot_id`, `sku`, `count` |

## Depots

| Operation | Method | Path | What it does |
|---|---|---|---|
| List depots | GET | `/v1/depots` | Address and opening hours |
| Change a depot | PATCH | `/v1/depots/{depot_id}` | Any of `name`, `address`, `hours`, `open` |
| Show the rota | GET | `/v1/depots/{depot_id}/rota` | Who works when; `week` as 2025-W41 |
| Write the rota | PUT | `/v1/depots/{depot_id}/rota` | `from` (a Monday) and `shifts` |

## Pricing

| Operation | Method | Path | What it does |
|---|---|---|---|
| Show the price list | GET | `/v1/pricing` | Day rates without VAT |
| Set a price | PUT | `/v1/pricing/{sku}` | `day_rate`, for new bookings |
| List discounts | GET | `/v1/pricing/discounts` | Codes, percentages and end dates |
| Add a discount | POST | `/v1/pricing/discounts` | `code`, `percent`, `until`; `sku` for one article |

## Invoices

| Operation | Method | Path | What it does |
|---|---|---|---|
| List invoices | GET | `/v1/invoices` | Filters `customer_id`, `month`, `owed` |
| Issue an invoice | POST | `/v1/invoices` | `booking_id` |
| Show an invoice | GET | `/v1/invoices/{invoice_id}` | With what is still owed |
| Download an invoice | GET | `/v1/invoices/{invoice_id}/pdf` | The same as a PDF |
| Send an invoice | POST | `/v1/invoices/{invoice_id}/send` | By email; `to` for another address |
| Void an invoice | POST | `/v1/invoices/{invoice_id}/void` | `reason`; only while nothing is paid |

## Payments

| Operation | Method | Path | What it does |
|---|---|---|---|
| List payments | GET | `/v1/payments` | Filters `invoice_id`, `kind` |
| Pay an invoice | POST | `/v1/payments` | `invoice_id` and `amount` |
| Refund a payment | POST | `/v1/payments/{payment_id}/refund` | `reason`; `amount` for a part |
| Release a payout | POST | `/v1/payments/payouts` | `amount`, `account`, `reference` |
| Book the provider's answer | POST | `/v1/payments/webhook` | `payment_id`, `result`, `reference` |

## Reports

| Operation | Method | Path | What it does |
|---|---|---|---|
| Show utilisation | GET | `/v1/reports/utilisation` | Share of days out, by depot; `month` |
| Show revenue | GET | `/v1/reports/revenue` | Net and VAT; `month` |
| Show a depot's day sheet | GET | `/v1/reports/depots/{depot_id}` | What goes out and comes back; `day` |
| Start an export | POST | `/v1/reports/exports` | `subject` and `month` |
| Fetch an export | GET | `/v1/reports/exports/{export_id}` | The rows |

## Users

| Operation | Method | Path | What it does |
|---|---|---|---|
| List users | GET | `/v1/users` | `role` narrows it |
| Add a user | POST | `/v1/users` | `role`, `name`, `email`, `password`; `customer_id` for a customer |
| Change a role | PATCH | `/v1/users/{user_id}/role` | `role`; not one's own |
| List a user's sessions | GET | `/v1/users/{user_id}/sessions` | Start, end and browser |

## API keys

| Operation | Method | Path | What it does |
|---|---|---|---|
| List keys | GET | `/v1/keys` | Without their secrets |
| Create a key | POST | `/v1/keys` | `name`; the secret is shown once |
| Revoke a key | DELETE | `/v1/keys/{key_id}` | At once |

## Audit log

| Operation | Method | Path | What it does |
|---|---|---|---|
| Read the audit log | GET | `/v1/audit` | Filters `by`, `target`, `since` |
| Purge old entries | POST | `/v1/audit/purge` | Entries older than two years |
