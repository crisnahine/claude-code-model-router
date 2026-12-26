# shedbook

The books of the Tarnbrook Tool Library. We lend drills, ladders, a carpet cleaner and some seventy other things to
members from a shed behind the village hall, on Wednesday evenings and Saturday mornings. This program keeps track of
what we have, who has it and what is late.

It needs Python 3.9 and nothing else. The books are three CSV files in `data/`, so that people can also open them in a
spreadsheet ([docs/books.md](docs/books.md)).

```
python3 -m shedbook items --category ladders --free
python3 -m shedbook lend T021 M014 --days 14
python3 -m shedbook back T021
python3 -m shedbook late
python3 -m shedbook export loans --since 2026-01-01 --out loans.csv
```

[docs/commands.md](docs/commands.md) has every command and option. [docs/desk.md](docs/desk.md) is for the volunteers at
the desk, and [docs/fees.md](docs/fees.md) says what a late loan costs.

For completion in bash, add `source /path/to/shedbook/completions/shedbook.bash` to `~/.bashrc`.

## Working on it

Read [CONTRIBUTING.md](CONTRIBUTING.md) first. The tests run with

```
python3 -m unittest discover tests
```
