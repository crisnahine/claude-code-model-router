# Runbook

## A service doesn't start

It needs the folder of its database, with room on the disk. `sqlite3.OperationalError: unable to open database file` means that the folder isn't there or belongs to someone else. `database is locked` for more than a few seconds means that a second copy of the service runs. Stop both, and start one.

## The audit trail is down

The gateway answers 503 to most requests, and its log has `TrailDown`. That is on purpose: we'd rather stand still than change things without a record.

1. Look at the disk of the host. The collector takes the files away every ten minutes, and when it hangs, they fill the disk.
2. Restart the collector: `systemctl restart trail-collector`.
3. When that doesn't help, move the oldest files to `/srv/trail/spare`, and tell the platform team. Never delete one.

Nothing needs repair in the databases afterwards. For the refunds and debits of those minutes, compare the tables `refunds` and `collections` with the bank's list: an entry with the status `sent` is one where we don't know what the bank did.

## The bank doesn't answer

`payments` keeps what the bank said in the column `error`. Rent that couldn't be collected isn't tried again by itself. Finance decides that the next morning, for each tenant.

## Someone can't sign in

- Five wrong passwords in a row lock an account for 15 minutes. There is nothing to do but wait.
- A disabled account looks the same from outside. The list of users shows its status.
- Never set a password for someone on the phone. The front desk checks who it is, and makes a new account when it must.

## The nightly run

| Time | What | How long |
| :-- | :-- | :-- |
| 01:00 | `documents.purge`, for files older than seven years | A minute |
| 01:30 | `repairs.close_stale` | Seconds |
| 02:00 | The bank import: `payments.record` for each line | Up to 20 minutes on the first of the month |
| 03:00 | `payments.collect_rent` | Up to an hour on the first of the month |
| 04:30 | Backups | Half an hour |

A step that was cut short can be started again: each of them skips what is done.
