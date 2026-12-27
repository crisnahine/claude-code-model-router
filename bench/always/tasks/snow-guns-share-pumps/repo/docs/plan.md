# The plan of a night

The snow master writes a plan in the afternoon, as JSON:

| Field | Meaning |
| :-- | :-- |
| `starts` | when the night begins, as `18:00` |
| `ends` | when it is over at the latest, usually on the next morning |
| `house` | what the pump house gives: `water` in litres per second, `air` in cubic metres per minute |
| `guns` | the guns: `water` and `air` that each one takes, and `urgent` for those at the race piste |
| `runs` | the runs, each with its `gun`, the time `at` which it is due and its `minutes` |
| `pumps` | changes in the pump house that are known, each with a time `at`, and the `water` or the `air` from then on |

A run asks the pump house when it is due. It starts later when it has to wait, and it still gets all its minutes.

`Night(house, guns, runs)` in `snowplant/night.py` does the runs of a plan. `await night.run()` returns how each of them went:
`done`, `stopped`, or `failed` with the name of the error. One run that fails doesn't disturb the others. `await night.stop()`
stops all runs, waits until the last valve is shut, and closes the pump house. The panel calls it when it gets too warm, or
when `ends` comes, or when somebody presses the button.
