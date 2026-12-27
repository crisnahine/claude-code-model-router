# fellboard

The board of the duty office at Skarnfell. Ilka, or whoever is on duty, writes down what comes in over the radio: gusts at the
gauges, lifts that were checked, faults. The program keeps that log and shows it.

```
python3 -m fellboard add checked crow
python3 -m fellboard add gust ridge 14 --at 2027-01-16T09:40
python3 -m fellboard log --on 2027-01-16
python3 -m fellboard wind --at 2027-01-16T10:20
python3 -m fellboard opening --at 2027-01-16T10:20
python3 -m fellboard changes --on 2027-01-16
```

`opening` says what is open and why the rest isn't, and `changes` when things opened and closed, by the rules in
[docs/opening.md](docs/opening.md).

- [docs/area.md](docs/area.md): the lifts, pistes and places, as `data/area.json` has them
- [docs/log.md](docs/log.md): the log of a day, and what can be in it
- [docs/opening.md](docs/opening.md): what is open, and when it closes

It needs Python 3.9 and nothing else. The tests run with `python3 -m unittest discover -s tests -t .`. How we write code here is in
[CONTRIBUTING.md](CONTRIBUTING.md).
