# The queue

The shop puts a mail into the queue in the same transaction as the thing that it is about, so there is no customer
without a welcome mail in the queue, and no mail about a customer who isn't there.

## What it promises

**Pennant accepts each mail in the queue exactly once: never twice, and never not at all.** That holds whatever happens
to the worker. A deploy kills it without a warning, at any point of its work. It is mostly back within seconds, but after
the storm in January the machine was off for two days. It holds for a relay that is slow, down or doesn't answer, too.

A mail ends without having been accepted only in one of these ways:

| State | When |
| :-- | :-- |
| `buried` | Pennant said that it will never take this mail, or its tries are used up. |
| `expired` | The mail had an end (see [mails.md](mails.md)) and it came before Pennant accepted the mail. |
| `skipped` | The customer doesn't want this kind of mail. |

All others end as `sent`. What Pennant has accepted is sent, and nothing that happens later changes that. When a worker is
killed after Pennant accepted a password link, and the hour is over by the time the next worker looks at it, the mail
still ends as `sent` and is in the history. The same goes for a newsletter whose reader opted out in the meantime.

Two mails with the same text to the same customer are still two mails, and both are sent.

## Holds

The worker takes up to 20 mails at a time, the oldest first, and holds them. A mail that is held is taken by nobody
else. A hold is for 10 minutes, and the worker renews it while it is at work on the mail, since a slow relay can make 20
mails take longer than that. When a hold runs out, the mail is ready again.

So a mail that a killed worker had taken goes out within 15 minutes of the start of the next worker, as long as Pennant
takes mail. It makes no difference whether the next worker has the same name.

There is one worker at a time. It runs on the shop's machine as `mail-1`, and as `mail-2` on the spare one.

## Tries

A try has failed when a request to Pennant got an answer that says "later", or no answer in time. The next try comes
after a wait: 1, 5 and 30 minutes, then 2, 6, 12 and 24 hours. When Pennant asks for a longer wait, it gets it.

The eighth failed try buries the mail. That is so even if one of the eight had no answer and Pennant may have accepted
the mail after all. There are few of those, and the support team looks them up with `trace`.

A worker that is killed has not failed a try. The mail that it held keeps the number of tries that it had, however often
that happens. A try that did fail counts once the worker has written it down. When the kill comes before that, the try is
forgotten, and so is a longer wait that Pennant had asked for.
