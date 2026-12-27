# skibus

The ski buses of Tarnhorn. The program reads the timetable of the season and says which buses leave a stop. Two things
hang on it: the screens at the stops, which ask for the next departures every half minute, and the posters in the
shelters, which the printer's in the village makes from the list of a whole day.

```
python3 -m skibus stops
python3 -m skibus next "Church Square"
python3 -m skibus next "Church Square" --at 2027-01-15T22:10 --count 4 --json
python3 -m skibus day "Church Square" --date 2027-01-15
```

It needs Python 3.9 and nothing else.

- [docs/timetable.md](docs/timetable.md): the files in `data/`, and what a day of service is
- [docs/screens.md](docs/screens.md): what `next` prints, for the firm that runs the screens
- [docs/posters.md](docs/posters.md): what `day` prints, for the printer's

The tests run with `python3 -m unittest discover -s tests -t .`.
