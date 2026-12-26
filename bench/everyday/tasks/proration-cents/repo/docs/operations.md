# Operations

## The nightly run

The scheduler asks for the invoices of every account whose period had its first day yesterday, by the clocks at the
account's place, and mails the text that `render` makes. There's one run per hour, since midnight comes at another hour
in each time zone. A run that failed can be started again: an invoice that has gone out isn't sent twice, since the
mailer keeps the numbers that it sent.

## Correcting an invoice

We never change an invoice that has gone out. Support writes a credit note in the finance system, with the number of the
invoice and the reason, and the difference is set off against the next payment. A mistake in the journal is put right
with a new entry. Nobody edits an old one.

## Reminders

| Days after the due date | What goes out | Only if at least this is open |
| :-- | :-- | :-- |
| 3 | A friendly note | 1.00 |
| 14 | A reminder | 5.00 |
| 28 | The final reminder | 5.00 |
| 42 | The desk is suspended | 20.00 |

An invoice is due 14 days after its date. What would go out on a weekend goes out on the Monday after, and never two on
one day. `python3 -m tollbook reminders 2026-11-04 12900` lists the days.

## New prices and tax rates

Prices are fixed for as long as a plan exists. A price rise is a new plan with a new code, so nobody's old invoices move.
Tax rates come from our adviser once a year. A rate that changes in the middle of a year hasn't happened to us yet; talk
to finance before you touch `data/tax_rates.json`.

## If the ledger import stops

1. Look for the document in the import's log.
2. Draw it up by hand: `python3 -m tollbook invoice FILE NUMBER --text`.
3. Compare it with [the billing rules](billing-rules.md), and tell finance and the billing team what you found.
