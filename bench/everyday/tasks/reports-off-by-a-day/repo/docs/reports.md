# The reports

Each command prints a table for people, or one JSON document with `--json`. Dates are trading days, as
[trading-day.md](trading-day.md) defines them. Amounts are in hundredths of the branch's currency.

## daily \<branch\> \<date\>

One trading day of one branch.

| Field | Meaning |
| :-- | :-- |
| `branch`, `date`, `currency` | What the report is about. |
| `starts`, `ends` | When the trading day starts and ends, in UTC (`2026-10-24T02:00:00Z`). |
| `orders` | One object per order, by time and then by number: `order`, `source` (`web` or `till`), `placed_at` in UTC, `kind` and `total`. |
| `sales`, `refunds` | How many of each. |
| `gross` | Sales less refunds. |
| `vat` | The VAT in `gross`. |

## week \<branch\> \<date\>

The seven trading days from that date on. `days` has one object per day: `date`, `sales`, `refunds` and `gross`. A day
without orders is there with zeros. `gross` at the top is that of the week.

## month \<branch\> \<YYYY-MM\>

All trading days of a calendar month, added up: `sales`, `refunds`, `gross` and `vat`, and `rates`, with `bps`, `gross`
and `vat` for each VAT rate that applied.

## export \<branch\> \<first\> \<last\>

For the accountants: one row per order of the trading days from `first` to `last`, both included, by time and then by
number. It is CSV, or a JSON list with `--json`, with the same columns: `date` (the trading day), `order`, `source`,
`placed_at` in UTC, `kind`, `total` and `vat`. The VAT of a refund is negative.

## due --at \<moment\>

The mail job runs this each half hour. For each branch it gives the last trading day that has ended at that moment
(UTC), so the job knows which daily report it can send. A branch without such a day has `null`. A trading day has ended
at the very moment at which the next one starts.

## check

Reads the whole data folder and lists lines that don't fit [data-format.md](data-format.md). It prints no figures.

## Errors

A command that can't do its work prints one line to standard error and exits with 2.
