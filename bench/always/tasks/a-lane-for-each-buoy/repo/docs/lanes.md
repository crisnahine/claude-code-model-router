# Lanes

The dishes hear messages from the buoys, and each message has to go through a slow piece of work: it's handed to the weather
service, which may take a second or a minute. `Lanes` stands in between. Any number of threads put messages in, and threads of
its own handle them.

```python
lanes = Lanes(handle, workers=4, room=100, pause=30, tries=3)

lanes.put(buoy, message, timeout=None)
lanes.flush(timeout=None)
lanes.close(drop=False)
lanes.waiting
lanes.failed
```

`handle(buoy, message)` does the work. `buoy` is a string, `message` can be anything, and the same message may be put several
times. All times are in seconds.

## Order

- The messages of one buoy are handled in the order in which they were taken, one after the other. The next one begins only
  when `handle` has returned for the one before.
- Messages of different buoys are handled at the same time, up to `workers` of them.
- The buoys take turns. A buoy joins the end of the line when a message of its is ready: when one is taken and the buoy has no
  other, or when `handle` is done with one and there is a next. Whenever a worker is free, the buoy at the head of the line
  has one message handled.

## Room

- At most `room` messages may wait. Those that are being handled don't count, all others do.
- `put` takes the message and returns at once when there is room. Every message needs room, also one that a free worker will
  begin with right away.
- When there's no room, `put` waits for it. Those that wait get room in the order in which they came, and a message counts as
  taken only when it has got room.
- With a `timeout`, `put` raises `Full` when there was no room in that time, and the message isn't taken. With 0 it doesn't
  wait at all.
- `handle` may put messages into the lanes that it works for, for instance a question to the buoy that sent the message. These
  are taken at once, room or no room, since the workers would end up waiting for each other otherwise. In other lanes `handle`
  has to wait for room like everybody else.

## When `handle` fails

- When `handle` raises an `Exception`, the message is tried again after `pause` seconds, until it has been tried `tries`
  times in all. It goes back to those that wait, room or no room. Until its pause is over the buoy's other messages can't go
  ahead of it, but the worker is free for other buoys.
- When the pause is over, the buoy joins the end of the line.
- When the last try fails, `(buoy, message, error)` is added to the list `failed`, with the error of that try. The buoy goes
  on with its next message as if this one had been handled.

## Flush

`flush` waits until all messages that were taken before the call are done, that is handled or failed, and returns `True`. What
is taken later doesn't make it wait longer. When `timeout` seconds pass before that, it returns `False`.

## Close

- After `close` has been called, `put` raises `Closed`. That goes for the calls that are waiting for room at that moment, too.
  Only what `handle` puts into its own lanes is still taken.
- `close` returns when every message is done and no thread of the lanes is running any more. Nobody wants to wait for pauses
  then: those that are going on end at once, and what fails from then on is tried again without a pause.
- `close(drop=True)` is for when there is no time. What waits is dropped, and only what is being handled comes to its end. If
  that fails with a try left, it is dropped as well, and so is what `handle` still puts. Returns a list of
  `(buoy, message)` with all that was dropped, in the order in which it had been taken. Without `drop`, the list is empty.
- `flush` returns `False` as soon as one of the messages that it waits for has been dropped.
- `close` may be called again, also while another thread is in it. It waits in the same way. `drop=True` can come after a
  `close` without it, and drops what still waits then.

## Whatever else

- `waiting` is the number of messages that wait now, with those that will be tried again.
- `flush` and `close` raise a `RuntimeError` when `handle` calls them for the lanes that it works for, which would wait for
  itself.
- While there's nothing to do, the lanes sleep. No thread wakes up now and then to see whether something has come. The
  station lives on batteries from November on.
- Times are those of `time.monotonic()`.
- `Full` and `Closed` are in `tideway/errors.py`.
