# Daybook

Daybook makes the sales reports of the Quillbrook noodle bars. It reads what the web shop and the tills wrote, and
prints figures by trading day. The branches get the daily report by mail each morning, the accountants take the export,
and the head office reads the week and the month.

It is plain Python (3.9 or later) with the standard library, and it writes nothing: each report is worked out from the
files each time.

```bash
python3 -m daybook daily leipzig 2026-10-24
python3 -m daybook week adelaide 2026-10-05
python3 -m daybook month porto 2026-10
python3 -m daybook export auckland 2026-09-25 2026-09-28
python3 -m daybook due --at 2026-10-25T04:30:00Z
python3 -m daybook check
python3 -m unittest discover -s tests -t .
```

Each command takes `--data DIR` for another data folder and `--json` for output that a program can read.

## Where to look

| Page | What it has |
| :-- | :-- |
| [docs/trading-day.md](docs/trading-day.md) | When a trading day starts and ends. All our figures hang on it. |
| [docs/data-format.md](docs/data-format.md) | The files in `data/`: branches, web orders, till logs, VAT rates. |
| [docs/reports.md](docs/reports.md) | What each command prints, field by field. |
| [docs/vat.md](docs/vat.md) | How the VAT in a price is worked out. |
| [docs/decisions/](docs/decisions/) | Why things are as they are. |
| [support/](support/) | What branches wrote to us, month by month. |

`data/` holds a cut of the real files, from the weeks that the last support notes are about. The whole archive is on the
reporting machine, in the same format.
