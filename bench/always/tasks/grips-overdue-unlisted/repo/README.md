# ropeyard

The maintenance book of the lifts at Kettlefell. It knows how long each lift ran, which part sits on which lift and when it was
tested, and says what is due. Grips, sheaves, brakes and hangers wear by the hours that they run, not by the calendar, so
everything here counts in hours and minutes of running.

```
python3 -m ropeyard due --on 2027-01-09
python3 -m ropeyard card G-114
python3 -m ropeyard hours
python3 -m ropeyard enter tested G-114 pass --at 2027-01-11T14:30 --by Kasia
```

The book is the folder `data/`; `--book DIR` takes another one. It needs Python 3.9 and nothing else.

- [docs/commands.md](docs/commands.md): the commands and what they print
- [docs/journal.md](docs/journal.md): the entries, and what they mean
- [docs/snapshots.md](docs/snapshots.md): what happens when a month is closed
- [docs/workshop.md](docs/workshop.md): who writes what, and when

The tests run with `python3 -m unittest discover -s tests -t .`.
