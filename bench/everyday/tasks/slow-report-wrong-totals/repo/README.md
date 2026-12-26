# Coldbook

Office reports of Quillmere Cold Stores: three stores (Harwick, Saltmere and Tolcross), around 80 customers, and what
each of them owes at the end of the month. Coldbook reads the rows that the dock terminals and the probes write to the
table service. It changes nothing there except where the office corrects a row by hand.

Python 3.9 or later and the standard library alone.

    python3 -m coldbook month 2026-11                  # the month report
    python3 -m coldbook --json month 2026-11           # the same as data
    python3 -m coldbook invoice C014 2026-11           # one customer's invoice
    python3 -m coldbook dock HAR 2026-11-03            # who used which door
    python3 -m coldbook stock 2026-11-30               # what is in the stores
    python3 -m coldbook temps 2026-11-03               # chambers out of their range
    python3 -m coldbook rates 2026-11-03 C014          # what a customer pays
    python3 -m coldbook --store https://tables.quillmere.example serve   # the office pages

Without `--store`, a command works on `data/`, a copy of part of the store that `coldbook copy` wrote on 4 December 2026.
`--calls` says how many calls to the store a command made.

| Where | What |
| :-- | :-- |
| `coldbook/reports/` | One module for each report, and one for each section of the month report |
| `coldbook/store.py`, `coldbook/backends/` | The store: the wrapper that reports use, and the places where rows can be |
| `coldbook/rates.py`, `fx.py`, `lookups.py` | Rates, exchange and customers, for all reports |
| `docs/month-report.md` | What the month report has to show |
| `docs/store.md` | The table service: its calls and its tables |
| `docs/invoice.md`, `dock-sheet.md`, `temperatures.md` | The other reports |
| `docs/office-day.md` | Who does what in the office, and when |

Tests: `python3 -m unittest discover -s tests -t .`
