# Quotabook

The boats of the Dunmorrow Producers' Organisation share out a yearly quota among themselves. Quotabook is where we enter each
landing, and it tells a skipper on the phone what he may still catch. Fourteen boats, six stocks, some 900 landings a year.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m quotabook left DM-12 cod
python3 -m quotabook land 2026-11-18 DM-12 cod 840 gutted
python3 -m quotabook report
python3 -m unittest discover -s tests -t .
```

| Page | What it holds |
| :-- | :-- |
| [quota-book.md](docs/quota-book.md) | The rules: what may be landed, swapped and carried over |
| [commands.md](docs/commands.md) | The commands |
| [data-files.md](docs/data-files.md) | The files in data/ |

[CONTRIBUTING.md](CONTRIBUTING.md) is for whoever changes the code.
