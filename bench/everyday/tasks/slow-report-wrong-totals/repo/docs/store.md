# The store

Our rows are in a table service that runs on a machine at Harwick. Every call to it is one trip over the site line and
takes about 80 ms, whether it brings one row or five hundred. `coldbook/backends/` has the ways to get at rows. Each is a
*backend* with the four calls below. `Store` in `coldbook/store.py` wraps a backend, and reports use that.

## Reading

    read(table, ids) -> rows

The rows with these IDs, at most 100 IDs in a call (more is a `ValueError`). They come in the order of their IDs, not in
the order asked for, and each once. An ID that has no row is left out. That is no error.

    scan(table, index, low=None, high=None, limit=500, after=None) -> (rows, next)

The rows whose value in the column `index` is from `low` to `high`, both included. `None` is no bound. The column has to
be `id` or one of those marked as an index below. Rows come in the order of that column and then of their IDs. A row with
nothing in the column isn't found.

A scan comes in pages. A page ends at `limit` rows, at 500 rows whatever the limit says, or at 64 KB, whichever is first.
So a page can be short and still not be the last. `next` is a text to give as `after` for the page that follows. After
the last page it is `None`.

Both calls give copies: a change to a row that you got changes nothing in the store.

## Writing

    put(table, row)
    remove(table, id)

`put` writes a whole row, over the one with the same `id` if there is one. Reports never write. Corrections do
(`coldbook/corrections.py`), and so do the terminals on the docks, all day long.

## The tables

Days are text, `2026-11-03`. An index is marked with a star. `id` can be scanned in every table. The ID of a move starts
with `M` and that of a job with `J`.

| Table | Columns | |
| :-- | :-- | :-- |
| `customers` | `id`, `name`, `currency`, `payer`*, `since`, `town` | `currency` is `GBP`, `EUR` or `DKK`. `payer` is the ID of the customer who pays for this one, or nothing. The only rows here that are ever removed on request. |
| `stays` | `id`, `lot`*, `customer`*, `site`, `class`, `positions`, `arrived`*, `left`* | One lot from its arrival until it leaves. `positions` is how many places it takes. `left` is `9999-12-31` while it is in store. `class` is `chill`, `frozen` or `deep`. |
| `moves` | `id`, `day`*, `site`, `door`, `customer`*, `kind`, `pallets`, `by` | `kind` is `in`, `out`, `turn` or `blast`. |
| `jobs` | `id`, `day`*, `site`, `customer`*, `service`, `quantity`, `note` | |
| `services` | `id`, `name`, `unit`, `pence`, `minimum` | What a job costs, for each unit and at the least. Around ten rows. |
| `rates` | `id`, `kind`*, `code`, `customer`*, `from`, `pence` | `kind` is `storage`, with a class as the `code`, or `move`, with a kind of move. `customer` is `*` for a standard rate. There is a standard rate for each kind and code from before our first day. No two rows have the same kind, code, customer and day. |
| `fx` | `id`, `currency`*, `day`*, `rate` | What a pound was worth, as text with four decimals. A row for each currency and each day that the bank is open. It is never closed for more than six days in a row. |
| `credits` | `id`, `customer`*, `month`*, `kind`, `of`, `percent`, `amount`, `reason` | `of` and `percent` for a `share`, `amount` for a `sum`. |
| `readings` | `id`, `at`*, `site`, `chamber`, `tenths` | A probe's reading, every half hour, in tenths of a degree. |
| `chambers` | `id`, `site`*, `class`, `places`, `warmest`, `coldest` | |
| `audit` | `id`, `at`*, `by`, `table`, `row`*, `before`, `after` | What was corrected by hand. |

The store holds everything since March 2025: about 60,000 moves and 25,000 stays by now, and more each day.
