# Dead air

`DeadAirWatch` in `lookout/dead-air.js` gets the level of what goes on air, one reading after the other, and says when the station
has gone silent and when it is back. The page says what it promises. All times are whole milliseconds, and it doesn't matter from when
they are counted: the watch never looks at a clock.

```js
const watch = new DeadAirWatch({ after: 20_000 });
for (const { at, db } of readings) for (const event of watch.level(at, db)) tell(event);
```

## Options

| Option | Default | What it is |
| :-- | --: | :-- |
| `quiet` | -48 | A reading below this level, in dB, is quiet. |
| `after` | 15000 | How long it has to be silent for an alarm. |
| `clear` | 3000 | How long there has to be sound for a silence to be over. |
| `remind` | 120000 | The time between two reminders. 0 means that there are none. |
| `gap` | 5000 | How long a reading counts when no other follows. |
| `planned` | `[]` | Silences that are meant, as `{ from, to }`. |

## Readings

`watch.level(at, db)` hands in a reading. A reading counts from its time on until the next one. So `level` first looks at the time up to
`at`, in which the reading before counted, and returns a list of what happened in it. Mostly that is nothing, and the list is empty.
What the new reading brings is in what the next call returns.

- A reading below `quiet` is quiet, and one that is exactly there is sound. A dead line has the level `-Infinity`, which is a reading like any other.
- A reading counts for `gap` at most. From then on it is quiet until the next one comes, whatever the level was: a meter that has gone silent is mostly
  on a line that has.
- Before the first reading there is nothing, neither sound nor silence.
- Two readings can have the same time. Then the later call counts.
- A reading that is earlier than the one before throws a `RangeError`, and a level that isn't a number, or is `NaN`, throws a `TypeError`. Such a reading is not
  taken: the watch goes on as if it had never come.

## Silence

A silence begins when it gets quiet. It is over when there has been sound for `clear` or longer without a break, and then it was over from the moment at
which that sound began. Sound that is shorter is a crackle. A silence goes on through any number of crackles as if they weren't there, and
their times don't add up.

When a silence has lasted for `after`, there is an alarm. If it is over before that, nobody hears of it. Exactly `after` is enough for an alarm, and
exactly `clear` is enough for the end of a silence.

There is no alarm while there is sound, since that might be the end. If the time for the alarm comes during a crackle, the alarm is given when the crackle is over.

While the silence goes on, there is a reminder each time that another `remind` has gone by since the alarm was given. One that would come during a crackle is left out,
and the next ones come when they would have come anyway.

## Planned silence

Some silences are meant, such as the minute at eleven on Remembrance Sunday, or the nights on which the transmitter is serviced. From `from` until `to`, everything
counts as sound, whatever the level is and also when there is no reading. If it is still quiet at `to`, a silence begins at that moment.
One that is shorter than `clear` and comes in a silence that goes on is a crackle like any other.

## Events

| `type` | `at` | When |
| :-- | :-- | :-- |
| `silence` | when the alarm was given | There is an alarm. |
| `still` | when it was due | A reminder. |
| `sound` | when the sound began | The silence is over. Only if there was an alarm. |

- Each event has `since`, the time at which the silence began. `sound` also has `lasted`, the time from there to `at`.
- `at` is the time at which it happened, which is mostly earlier than the reading that brings it to light. When one call returns several events, they are in the
  order of `at`.
- `watch.alarm` is `true` from the call that returns `silence` on until the one that returns `sound`, and `false` at any other time.

An event may have more in it than this page says, for the log or for the screen in the studio. That changes with every version, as do the words of the errors, and what
happens when a reading is wrong in two ways at once. So nobody should count on any of it.
