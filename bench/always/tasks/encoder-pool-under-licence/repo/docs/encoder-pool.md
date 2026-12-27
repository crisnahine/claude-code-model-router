# The encoder pool

The relays and the night's work share the four sessions of the [encoder box](box.md). `gantry/encoder-pool.js` hands them out, and nobody
else calls `open()` or `close()`. This is what we agreed on with the studio on 1 December. What is in the code today is a stopgap: it opens a
session for whoever asks and counts nothing.

## How it is used

```js
const pool = new EncoderPool({ box, clock, sessions: 4, forLive: 1, patience: 20_000, idle: 120_000 });

const loan = await pool.borrow({ kind: 'live', signal });
await loan.session.encode(block, 'mp3');
loan.giveBack();                    // or loan.giveBack({ broken: true })
```

`kind` is `'live'` for the relays and `'archive'` for the night's work. `signal` is an `AbortSignal` and may be left out. All times are in
milliseconds and by `clock`. `borrow` promises a loan. In place of a loan there can be an `EncoderError` (`gantry/errors.js`) with
one of the codes below, or the reason of the signal.

## What it promises

**The licence.** There are never more sessions than `sessions`, counted as the box counts them. One that is being closed is still one of
them.

**Room for live.** Archive work never has more than `sessions - forLive` sessions. That counts those that it has borrowed and those that
are being opened or checked for it. Live requests can have all.

**Nobody waits without a reason.** A request gets a session right away if its kind can have one more and there is one that is free, or room for
a new one under the licence. A free session comes before a new one, and of several free ones it's the one that was given back last.

**In turn.** All others wait. When a session is free again, or there is room for a new one, a live request comes before an archive request, and
of the same kind the one that asked first comes first. An archive request that can't have a session yet holds nobody up.

**Only good sessions.** A session that has been lent before is checked before it is lent again. If its `check()` answers anything but `true`, fails, or has
no answer after 2,000 ms, the session is closed, and the request goes on with the next one, by the same rules and in its old place: before everybody of its
kind who asked later. A session that was just opened needs no check.

**What is done for a request is for that request.** While a session is being opened or checked for it, it gets no other. If `open()` fails, that request fails
with the code `'OPEN'` and with the error of the box as its `cause`. The others don't notice, and the room is for whoever is next.

**Patience.** A live request that has no session after `patience` fails with the code `'PATIENCE'`, whatever it is waiting for at
that moment. Archive work has time: its requests wait for as long as it takes.

**Giving up.** When its signal is aborted, a request that has no session yet fails at once with the reason of the signal. If the signal was aborted
before it asked, the box doesn't hear of it. Once the session is lent, the signal means nothing to the pool.

**Nothing gets lost.** If a request fails while a session is being opened or checked for it, that goes on to its end. Then the session is free like one that was
given back, and so is the room if it came to nothing.

**Once is enough.** The first `giveBack()` of a loan counts, and any other does nothing. With `{ broken: true }` the session is closed and never lent again.

**Not for ever.** A session that has been free for `idle` is closed.

**The end.** `pool.close()` ends the pool. Every request that has no session yet fails at once with the code `'CLOSED'`, and so does every later one. Sessions that
are free are closed right away, the others as soon as they are given back, or opened or checked. The promise of `close()` is fulfilled when the box counts no
session of ours any more. It never fails, and it can be called again.

**Nothing is left behind.** No timer of the clock is running that nobody needs any more: not for a request that is over, not for a check that has its answer, and
none at all after the end. A request that is over has no listener left on its signal. An error of the box that no request gets, such as a `close()` that fails, is dropped.

## Who uses it

`relay.js` borrows `live` sessions with its own signal, and `files.js` borrows `archive` ones. What [relays.md](relays.md) and [files.md](files.md)
promise stays, and there is this for both:

- Whoever borrows gives back, however it ends: a relay that is stopped or whose partner has gone, a recording that can't be made.
- A session whose `encode()` has failed is given back as broken. Any other is still good.
- A session that is given back has nothing left to do. If a part is being encoded when somebody has to stop, that comes to its end first, and then the session is
  given back.
- When one of the three files of a recording can't be made, the other two stop: they take no further part, and one that has no session yet stops waiting for it.
  `makeFiles` fails with the first error, and not before all that it had borrowed is given back.
- `makeFiles` takes a `signal`, too. When it is aborted, all three stop in the same way, and `makeFiles` fails with its reason. `runNight` has a `signal` in its
  options and hands it on.
