# Operations

For whoever is on call.

## The nightly jobs

`python3 -m shop.jobs.runner` runs at 02:10 UTC. It runs each job in turn and writes one line for each: its name, how
many items it dealt with and how long it took. When a job ends with an exception, the runner logs it, goes on with the
next job and exits with 1 at the end, which pages you. Every job can be run again at any time by its name:

    python3 -m shop.jobs.runner cancellations

| Job | What it does | When it stops halfway |
| :-- | :-- | :-- |
| `cancellations` | Cancels and refunds what customers called off | Run it again. It picks up what is still `cancel_requested`. |
| `stuck_refunds` | Mails staff the refunds in `processing` for over a day | Run it again |
| `low_stock` | Mails the buyers what is about to run out | Wait for the next night |

## Refunds that are stuck

The mail lists each refund with its order and amount. Look the reference up on Paywick's pages. If they have it, ask
them to send the event again. If they never got it, a developer sets the refund to `failed`, and staff ask for it anew.

## Mail

Nothing sends mail straight away. `notifications.queue` writes it to the `outbox` table, and the mail relay, which is
another team's, empties that every minute. If mail stops, look at the relay's page first.

## Restoring a backup

Stop the API, copy the file back, run `python3 -m shop.admin migrate`, start the API. The relay sends again what
was in the outbox at the time of the backup. Tell customer service before you do it.
