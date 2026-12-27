# What is open

These are the rules that the duty office, the lift master and the patrol go by. All three signed this page in December.

`board(area, entries, at)` in `fellboard/opening.py` says for a moment what is open. `changes(area, entries, day)` says when things
opened and closed in the course of a day. `area` is an `Area`, `entries` what `DayLog.read` returns for that day, `at` a
`datetime` with whole minutes and `day` a `date`. For a moment, only the entries up to and including that minute count, also when
`entries` has later ones. Nothing carries over from the day before.

## 1. New entries in the log

| Kind | About | Value | Meaning | In `fellboard log` |
| :-- | :-- | :-- | :-- | :-- |
| `opened` | a piste | | the patrol has opened it | `Raven opened by the patrol` |
| `closed` | a piste | | the patrol has closed it | `Raven closed by the patrol` |
| `danger` | | 1 to 5 | the avalanche danger from now on | `avalanche danger 3` |
| `blast` | a zone | | the patrol is about to blast there | `blasting in North Bowl` |
| `safe` | a zone | | the zone is safe again | `North Bowl is safe` |
| `winch` | a piste | | a groomer works there on a winch, with a steel rope across the piste | `winch on Raven` |
| `winch-off` | a piste | | the rope is gone | `winch off Raven` |

`danger` isn't about anything, so its value comes right after the kind: `06:30 danger 3`. `add` takes the new kinds like the others.
`samples/2027-01-20.log` is a morning that Ilka wrote down in this way.

## 2. Reasons

What is closed has one reason. It is the first one in these lists that holds:

| Lifts | Words | Section |
| :-- | :-- | :-- |
| `hours` | outside its hours | 3 |
| `fault` | fault | 3 |
| `check` | not checked yet | 3 |
| `wind` | wind | 3 |
| `gauge` | no wind reading | 3 |
| `cut-off` | can't be reached | 5 |
| `no-way-home` | no way home | 5 |
| `last-ride` | last ride is over | 6 |

| Pistes | Words | Section |
| :-- | :-- | :-- |
| `patrol` | not opened by the patrol | 4 |
| `danger` | avalanche danger | 4 |
| `blasting` | blasting | 4 |
| `winch` | winch | 4 |
| `cut-off` | can't be reached | 5 |
| `no-way-home` | no way home | 5 |

## 3. A lift by itself

- **Hours.** Guests can get on from `first` to `last`, both of these minutes included.
- **Fault.** A lift is closed from a `fault` until it is `repaired`.
- **Check.** A lift opens once it was `checked` on that day. After a fault that check is void: when the lift is repaired, it has to be
  checked again. A check while the fault lasts doesn't count.
- **Wind.** A lift with a `gauge` goes on hold with a gust of `hold` m/s or more. A reading is *calm* for a lift when it is at least
  4 m/s below its `hold`. The hold ends with the first calm reading that comes 20 minutes or more after the last reading that
  wasn't calm. So readings between calm and `hold` don't stop a lift that runs, but they keep one waiting that is on hold.
- **No reading.** When the last reading of its gauge is more than 15 minutes old, or there was none on that day, the lift is closed
  until the next reading. A hold goes on meanwhile.

## 4. A piste by itself

- **Patrol.** A piste is open only after the patrol has `opened` it on that day, and until it has `closed` it.
- **Avalanche danger.** A piste with an `up_to` is closed while the danger is higher than that. It is also closed as long as there is
  no `danger` in the log of that day.
- **Blasting.** A piste is closed from a `blast` in one of its zones until that zone is `safe`. One `safe` is enough after several
  blasts in the same zone.
- **Winch.** A piste is closed from `winch` to `winch-off`.

## 5. Getting there and getting home

Guests move over what is open: up with lifts, down with lifts that have `down`, and down pistes. They can *get to* a place if there is
a way to it from a place in the valley. They can *get home* from a place if there is a way from it to a place in the valley, and
for that a black piste doesn't count, since not everybody can ski it. In the valley they are there and at home already.

A lift or a piste is only open if guests can get to its `from` and can get home from its `to`.

Each one that closes for this can cut off others. So start with all that sections 3 and 4 leave open, and take out what doesn't meet
this rule until all that is left does. The order in which you take them out makes no difference to what is left in the end.

The reason goes by what is left in the end: `cut-off` if guests can't get to its `from`, and `no-way-home` if they can.

## 6. The last ride

Lifts stop at different times, so somebody could ride up in time and not get home any more. Each lift that section 5 leaves has a last
ride. It is the last minute at which a guest can get on at its `from`, not after its own `last`, and still get home after the ride.

On the way home the guest needs `ride` minutes for each lift and `minutes` for each piste, over what section 5 leaves and without black
pistes, and has to get on each lift, up or down, no later than at its `last`. If there are several ways, the one that allows the
latest ride counts.

A lift is closed when its last ride is before the moment that is asked for. This closes nothing else: whoever is up there still needs
the rest to get down.

## 7. What comes out

`board` returns a dict, and `python3 -m fellboard opening --at 2027-01-16T10:20 --json` prints the same as JSON:

```
{"at": "2027-01-16T10:20",
 "lifts": [{"id": "crow", "name": "Crow Chair", "open": true, "reason": null, "last_ride": "15:48"}, ...],
 "pistes": [{"id": "raven", "name": "Raven", "grade": "blue", "open": false, "reason": "winch"}, ...]}
```

Lifts and pistes are in the order of the area. `reason` is `null` for what is open, and `last_ride` is `null` for what is closed.

Without `--json` it prints the board for the wall:

```
Skarnfell, 2027-01-16 10:20
Lifts
  Crow Chair: open, last ride 15:48
  Mill Tow: closed, fault
Pistes
  Raven (blue): closed, winch
  Long Mile (red): open
```

`changes` returns a list with one dict for each time that a lift or a piste opens or closes:

```
[{"at": "08:31", "id": "crow", "open": true, "reason": null},
 {"at": "11:07", "id": "crow", "open": false, "reason": "wind"}, ...]
```

Before 00:00 everything counts as closed. From 00:00 on, each minute of the day is compared with the one before. When only the
reason or the last ride changes, that isn't listed. The changes of one minute are in the order of the board, lifts first.

`python3 -m fellboard changes --on 2027-01-16` prints them, one per line, with `--json` as JSON:

```
08:31 Crow Chair opens
11:07 Crow Chair closes, wind
```

If nothing changed all day, it prints `No changes`. Without `--at` or `--on`, both commands take the present minute or day.
