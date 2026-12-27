# snowplant

Makes the snow at Grauwacht. Twenty guns stand along the three lower pistes, and one pump house feeds them with water and
compressed air. On a cold night the guns want more than the pumps give, so they take turns. This program starts and stops
the guns by the plan of the night and sees to it that they share the pump house.

It runs on the computer in the pump house, which has Python 3.9 and nothing else.

```
python3 -m snowplant check data/plan-monday.json
python3 -m snowplant simulate data/plan-monday.json
```

`check` looks for mistakes in a plan. `simulate` plays the whole night in a moment, with guns that aren't there, and prints
when each run would really make snow. The real night is started by `snowplant.night.Night`, from the panel in the hut.

- [docs/pumphouse.md](docs/pumphouse.md): how the guns share water and air
- [docs/guns.md](docs/guns.md): what a gun does in a run, and its valve
- [docs/plan.md](docs/plan.md): the plan of a night, and what stops it

The tests run with `python3 -m unittest discover -s tests -t .`. They play their nights with the clock in
`snowplant/simclock.py`, so none of them really waits.
