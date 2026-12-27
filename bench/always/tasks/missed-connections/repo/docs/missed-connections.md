# When a connection is missed

*Agreed on 12 October 2026 by Ingrid Vossberg (desk), Tomasz Rell (yard) and Pia Lindahl (customers). Not built yet. Today the desk does it by hand, and two people do it in two ways.*

There are two new commands.

- `late ARRIVAL TIME`: the arrival is expected at another time now.
- `cancel TRAIN`: the train doesn't run.

Both find the boxes that miss their train and give them another one. The words are those of [hub.md](hub.md), and what it says about ready, closing, room, dangerous goods and groups holds here too.

## 1. Which boxes

1. After `late`, a box of this arrival misses its train when it is booked and no longer ready by the closing time of its train.
2. After `cancel`, every box that is booked on the train misses it.
3. When one box of a group misses its train, the whole group does, with the boxes that come in on other arrivals.
4. Nobody else is touched. A box that still makes its train keeps it, even if it could have an earlier one now. A box that is waiting goes on waiting.

## 2. Parties

A **party** is a group that has missed its train, or one box without a group that has. It's rebooked as a whole. For a party count

- the `deliver_by` that is the earliest of its boxes, or none if none of them has one,
- the `booked` that is the earliest of its boxes,
- the lowest of its box numbers. Box numbers are compared as text.

## 3. Who comes first

First, all parties leave the train that they have missed. Then they get a new one, one party after the other. What a party has taken is no longer free for the next.

1. Parties of express customers come before those of standard customers.
2. Then the earlier `deliver_by` goes first. Parties without one come after those that have one.
3. Then the earlier `booked`.
4. Then the lower box number.

## 4. Which train

A train is **possible** for a party when

- it is `planned` and goes to the same place,
- its closing time isn't before the time of the command,
- all boxes of the party are ready by its closing time,
- it has room for the whole party: units, kilos and sockets,
- and none of the party's boxes is of a class that can't travel with a box on this train.

Express parties can have any possible train. A standard party gets an ordinary train, one that isn't `fast`. There is one exception: when the party has a `deliver_by`, no possible ordinary train arrives by then, and a possible fast one does, it can have a fast one.

Of the trains that it can have, a party gets the one that arrives first. When two arrive in the same minute, it gets the one that departs later, and when that is the same too, the one with the lower number, compared as text.

## 5. What comes out

| Outcome | When |
| :-- | :-- |
| `rebooked` | The party has a train, and it arrives by the party's `deliver_by`. To the minute is still fine. A party without a `deliver_by` is always `rebooked` when it has a train |
| `late` | The party has a train, but it arrives after the party's `deliver_by` |
| `waiting` | There is no train that it can have. Its boxes get no train and the status `waiting` |

Every box of a party has the outcome of the party.

## 6. What is written

[data.md](data.md) has the parts of the file. [journal.md](journal.md) says what every entry in the journal and every notice has, and which customers get no notice.

**The arrival or the train.** `late` changes `expected`, and `cancel` sets the `status` to `cancelled`.

**The journal.** First one entry for the command, also when no box misses its train: `what` is `expected` with `arrival` and `time`, or `cancelled` with `train`. Then one for each box, in the order in which the parties got their turn, and within a party by box number. Its `what` is the outcome, and it has `box`, `from` (the train that was missed), `to` (the new one, or null) and `because`: `A78 late` or `D411 cancelled`.

**Notices.** Each customer who has a box in it gets one notice for the command, in the order of their codes, compared as text. Its `subject` is one of these, with the numbers in place:

```
A78 is late: 1 of your boxes is affected
A78 is late: 3 of your boxes are affected
D411 is cancelled: 1 of your boxes is affected
D411 is cancelled: 3 of your boxes are affected
```

It has one line for each box, by box number:

| Outcome | Line |
| :-- | :-- |
| `rebooked` | `KLTU2204171 goes on D415 and arrives in Velmen on 4 Nov at 06:10.` |
| `late` | `KLTU2204171 goes on D415 and arrives in Velmen on 4 Nov at 06:10. That is later than you asked for.` |
| `waiting` | `KLTU2204171 has no train to Velmen yet. We are looking for one.` |

**The output.** One line for each box, in the order of the journal: the box, the old train, `->`, the new one or `-`, and the outcome, like `KLTU2204171  D411 -> D415  rebooked`. When no box misses its train, it is `Nothing to rebook.`

With `--try` behind the command (`late A78 2026-11-03T16:30 --try`) the output is the same, but nothing is written.

## 7. What is refused

An arrival or a train that there isn't, an arrival that is `in`, a train that isn't `planned`, a time that isn't written as in the file, and a time for an arrival that lies before the time of the command. As with all commands: one line, exit code 1, and no change to the file.

## 8. An example

With `data/tuesday.json`, `late A78 2026-11-03T16:30` at 12:30 prints

```
KLXU3051942  D411 -> D413  rebooked
KLXU3051958  D420 -> D422  rebooked
KLTU5590022  D411 -> D415  late
KLTU2204171  D411 -> D415  rebooked
KLTU4417720  D411 -> D419  rebooked
KLTU4417735  D411 -> D419  rebooked
KLTU4417741  D411 -> D419  rebooked
KLTU2204187  D411 -> D415  rebooked
```

The first one of these leaves this entry in the journal:

```json
{"at": "2026-11-03T12:30", "what": "rebooked", "box": "KLXU3051942", "from": "D411", "to": "D413", "because": "A78 late"}
```

And Haldane Tiles, whose group G7 also waits for A80, gets this notice:

```json
{"at": "2026-11-03T12:30", "customer": "C31", "subject": "A78 is late: 3 of your boxes are affected",
 "lines": ["KLTU4417720 goes on D419 and arrives in Velmen on 4 Nov at 11:20.",
           "KLTU4417735 goes on D419 and arrives in Velmen on 4 Nov at 11:20.",
           "KLTU4417741 goes on D419 and arrives in Velmen on 4 Nov at 11:20."]}
```
