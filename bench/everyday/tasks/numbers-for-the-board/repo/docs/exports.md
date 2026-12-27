# The exports

Taken on 5 October 2026 for the third quarter. Dates are YYYY-MM-DD unless it says otherwise.

## Billing: `customers.csv`, `subscriptions.csv`, `plans.csv`

Complete, from the first day of the company on.

- `customers.csv`: `kind` is `customer`, `demo` (what sales shows to people) or `staff` (friends and our own cafe). Demo
  and staff accounts have subscriptions and invoices like anybody else, which nobody pays.
- `subscriptions.csv`: `unit_price` is the price of a seat for one `period`, a month or a year, in `currency` and before
  `discount_pct`. `ends_on` is the last day of a subscription that ended or was cancelled, and it can lie ahead. A
  subscription is paused from `paused_from` to `paused_until`, both days included, and without an end if `paused_until`
  is empty. When a customer takes more seats, fewer seats or another plan, the old subscription ends and a new one starts
  the day after.
- `plans.csv`: the price list of today. Older customers keep the price that they started with, so `subscriptions.csv` is
  what counts.

## Billing: `invoices-<month>.csv`

One file a month, from April 2026 on. It has every invoice that was written or changed in that month, as it stood at the
end of the month. `invoices-2026-10.csv` goes up to 5 October. So an invoice is in two files if it was written in June
and paid in July, and the row in the latest file is the one that counts. The month in the file's name says nothing about
`issued_on`: an invoice can be written some days later than it is dated.

`net` and `vat` are in `currency`. `status` is `draft`, `open`, `paid` or `void`. Every invoice from before April 2026 is
paid.

## The accountant: `credit-notes.csv`

Another tool, with semicolons, decimal commas and dates as DD-MM-YYYY. Amounts are positive and in the currency of the
invoice.

## The bank: `rates.csv`

`per_eur` is what one euro cost in that currency, on average over the month.

## Support: `tickets-<month>.csv`

Every ticket created in that month. `customer` is empty if the sender has no account. `first_reply_at` is empty if we
haven't answered. `state` is `open`, `closed` or `merged`; a merged ticket goes on in another one.

We have a new support desk since 1 September 2026. Both desks write when a ticket was created in UTC. The new one writes
our replies in the time of the office that sent them, Utrecht or Porto, with its offset.
