# The outbox

The weather office doesn't want a request for each reading, but batches. All tasks of the station put their readings into one
outbox, which sends them. Each task can wait until the office has its reading.

```js
import { Outbox } from '../lib/outbox.js';

const outbox = new Outbox({ send, clock, size: 20, wait: 5000, room: 200, tries: 4, pause: 1000 });

const receipt = await outbox.add({ buoy: 'KB4', time: '2026-12-03T04:10:00Z', wave: 2.4, gust: 17.9 });
await outbox.flush();
await outbox.close();
outbox.waiting; // the number of readings that wait to be sent
```

`send(batch)` makes the request and returns a promise of the receipt. `clock` has `now()`, `setTimeout(run, ms)` and
`clearTimeout(timer)`, and the outbox knows no other time. The numbers above are the defaults, times are in milliseconds.

## Batches

1. A batch is `{ id, readings }`. The first one has the id 1, and each further batch the next number.
2. A batch is sent as soon as `size` readings wait, or as soon as the one that has waited longest has waited for `wait`,
   whichever comes first. All that wait go along, up to `size`, in the order in which they were added.
3. Only one batch is on its way at any time. What is added in the meantime waits for the next one. When the office has answered,
   rule 2 goes for what waits by then: if there's enough of it, or if one has waited long enough, the next batch is sent at
   once, and if not, when the time has come. A reading's time runs from when it was added, whatever else is going on.
4. The promise of `add` is fulfilled when the office has accepted the batch with the reading, with the receipt of that batch.

## The same reading again

Buoys correct themselves. Two readings with the same `buoy` and the same `time` are the same reading.

5. When a reading is added while the same one is waiting, the new one takes its place in the order, and the time that the old one
   has waited counts for it. Only the new one is sent, and the promises of both are fulfilled with the receipt.
6. A batch that is on its way doesn't change any more. When a reading is added that is in this batch, it waits for the next one like
   any other.

## When a request fails

7. When `send` rejects or throws, the same batch is sent again, with the same id and the same readings, after `pause`. When that
   fails, too, it's after twice that time, then after four times, and so on. Until then it counts as on its way.
8. When the error has a `retryAfter`, that many milliseconds go by instead of the pause that would have been next. The pauses after
   it are as long as if nothing had been special about this one.
9. A batch is given up when it has been sent `tries` times, or at once when the error has `final: true`. The promises of its readings
   are rejected with the last error, and the outbox goes on with what waits.

## Room

10. No more than `room` readings may wait. When there are as many, the promise of `add` is rejected with an `OutboxFull` and all
    others stay. What is on its way doesn't count, and a reading that takes the place of the same one always has room.
11. `add` itself never throws. What is wrong comes with the promise.

## Flush and close

12. `flush` sends what waits without looking at the time, in as many batches as it needs, one after the other. A pause after a
    failed request isn't shortened by it.
13. The promise of `flush` is fulfilled when all readings that were added before the call have been accepted or given up, those
    on their way too. It isn't rejected when one was given up, and it doesn't wait for readings that were added later.
14. `close` does what `flush` does. From the call on `add` is rejected with an `OutboxClosed`. When the promise of `close` is fulfilled,
    no timer is left on the clock. It may be called several times.

## What isn't promised

- How many turns of the event loop something takes. When all that can happen without time going by has happened, the above is so.
- The words of errors, and other fields in a batch. The readings in it equal those that were added, but may be copies.
- In which order promises are fulfilled when several are at the same moment.
- Whether readings that are added while a `flush` is going on are hurried as well.
