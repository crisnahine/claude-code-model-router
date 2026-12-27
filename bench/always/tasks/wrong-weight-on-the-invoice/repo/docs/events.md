# Events

Everything that happens in the hall is an event in the journal. An event is a JSON object with a number `seq`, a local time
`at`, a `type`, and what else its type needs. The state of the hall is what all events in the order of their numbers have
made of it, and nothing else.

## Boxes

`landed`: a vessel brings boxes ashore. `boxes` has a list for each of them: label, species, grade and weight.

    {"seq": 812, "at": "2026-11-12T04:12:09", "type": "landed", "vessel": "AV-114", "boxes": [[611, "cod", 3, 314]]}

Weights are in units of 100 g, so this box has 31.4 kg.

Labels come from a roll that goes from 1 to 1,000 and then starts again. So **a label names the box that got it last**. An
older box that had the same label is still that older box: what happens to the new one doesn't touch it. A label is never
printed again while the box that has it is still in the hall.

`box.reweighed`: the control scale has found another weight. `box` is the label, `weight` the new weight. It takes the place
of the old one everywhere, whether the box has been sold or not. It can be more or less than before, and it can come days
after the sale.

`box.regraded`: the same with the grade.

`box.returned`: a buyer brings a box back. It no longer belongs to the sale that it went in: the buyer doesn't pay for it and
the vessel gets nothing for it, as if nobody had taken it. The crate comes back with the box. A box that came back can
be offered again, in a lot of its own. It never goes back into the lot that it was sold from, even if the rest of that lot
is still on the clock.

## At the clock

`offered`: a lot goes on a clock. `boxes` has the labels in the order in which they stand in the hall. They are of one vessel
and one species. A clock has one lot at a time.

`sold`: somebody pressed. The event names the clock, not the lot: it's the one that is on that clock. `price` is in cents
per kg. The buyer takes the first `count` boxes of those that are left, in their order, or all of them if there is no
`count`. What is left stays on the clock for the next one, and a lot of which nothing is left goes off the clock.

`passed`: nobody wants the rest of the lot at any price. It goes off the clock, and its boxes can be offered again.

Sales are numbered from 1 on in the order in which they come.

## Buyers

`buyer`: a new buyer, with a number and a name. Each has an account of its own at first.

`buyer.renamed`: the account that `buyer` belongs to gets another name.

`buyer.merged`: `buyer` has been taken over by `into`. Both belong to one account from then on, the one of `into`, which keeps
its name. All that either number has bought and all crates that either has brought back are on this account, and so is
whatever the two do later. People go on using both numbers at the clocks. The account lists its numbers in the order in which they
came to it.

`crates.back`: a buyer brings back `count` empty crates.
