# The hoists

From January the landing quay has four hoists instead of one. This page says who gets which of them, and when. The harbour office
and the crews agreed on it, and `quaydesk/hoists.py` has to do it.

## What it looks like

    hoists = Hoists([("north", 5), ("mole", 5), ("south", 12)], engineer, every=40, limit=600)

    async with hoists.turn("SG-41", 3.5, live=False, patience=None) as name:
        ...  # the vessel is under the hoist `name`

`Hoists` gets the name and the tonnes of each hoist, in the order in which they stand on the quay. `engineer.inspect(name)` is a
coroutine, see [Inspections](#inspections). `quaydesk/app.py` makes the object before the event loop runs, and then all of it is
used in that one loop.

Seconds are seconds of the event loop, `loop.time()`. Our tests run a loop whose clock jumps (`tests/helpers.py`), so nothing
here may look at another clock. Whoever waits is woken when it's his turn. Nobody looks again and again whether it is.

The errors are those of `quaydesk/errors.py`.

## A turn

A vessel asks as the block is entered, with its number and the tonnes that have to be lifted. The inside of the block runs once the
vessel has a hoist. The turn is over when the block ends, however it ends: by itself, by an exception, which passes through, or
because the task was cancelled. From that moment on the hoist is there for others, and the crew doesn't wait for
anything any more.

- A hoist has one vessel at a time, and lifts what it has tonnes for, up to and including that number.
- A vessel has one turn or one place in the line. If it asks again meanwhile, that raises `AlreadyThere` at once, and
  the turn or the place that it has stays as it is.
- A load for which no hoist on the quay is strong enough raises `TooHeavy` at once. A hoist that is under inspection or out
  of order counts here: it will be back.

## The line

A vessel for which there is no hoist waits in the line. Live catch stands before everything else. Apart from that, the line has the
order in which they asked.

Whenever a hoist is there to be had, or a vessel comes, the line is gone through from the front. Each vessel in turn gets the hoist
with the fewest tonnes among those that are free and strong enough for it, and of two equal ones the first on the quay. If there is
none, it goes on waiting, and the next vessel in the line is looked at. So a small boat can pass a big one that has to wait for
the big hoist, but nobody ever gets a hoist that a vessel further ahead could have used.

This all happens at once, not a while later.

## Giving up

`patience` is for how many seconds a vessel waits in the line. If it has no hoist by then, `GaveUp` is raised. `None` means
that it waits as long as it takes. A vessel whose task is cancelled while it waits leaves the line too. The others keep
their places, and a vessel that is gone can come and ask again.

It can happen that a vessel goes in the very moment in which it is given a hoist. Then the hoist is there for the next one again, as
if nothing had been. No hoist is ever left with a vessel that is gone, and a vessel that never came under the hoist
hasn't had a turn.

## Inspections

A hoist that has had `every` turns since the last inspection has to be inspected before anybody gets it again. That begins by
itself when the turn is over, with a call of `engineer.inspect(name)`. It's no business of the crew: they are gone, and nothing
that happens to their task changes anything for the inspection. The other hoists go on meanwhile, and several can be under
inspection at the same time.

- When `inspect` comes back, the hoist is free again.
- When it raises, the hoist is out of order.
- When it takes longer than `limit` seconds, it is cancelled and the hoist is out of order.

`hoists.repaired(name)`, which is no coroutine, says that a hoist that was out of order works again. It is free from then on, as if it
had just been inspected. For a hoist that isn't out of order, it changes nothing.

## Closing

`await hoists.close()` ends the day. From the call on, whoever asks gets `Closed`, and so does everybody who is in the line. A vessel
that has a hoist keeps it until its turn is over, and an inspection that runs goes on to its end. No new inspection begins:
the hoist is simply free. `close` comes back when no vessel has a hoist and no inspection runs any more.

It can be called more than once, and each call comes back at that point. If the task of a call is cancelled, the hoists are
closed nevertheless.

## What the board shows

`hoists.status()`, which is no coroutine, says how things are at this moment:

    {"hoists": [{"name": "north", "state": "lifting", "vessel": "SG-41", "turns": 12},
                {"name": "mole", "state": "free", "vessel": None, "turns": 3},
                {"name": "south", "state": "inspection", "vessel": None, "turns": 40}],
     "line": ["SG-9", "SG-120"]}

The hoists are in the order of the quay and the line in its own. `state` is `free`, `lifting`, `inspection` or `out`. `vessel` has a value
while the hoist is `lifting`. A vessel that was given a hoist is under it from then on, and no longer in the line. `turns` is how many
turns have ended there since the last inspection or repair. It goes back to 0 when one of the two makes the hoist free again, so
a hoist that is out of order still shows the number that it had.
