# Postmortem of INC-2112

| Field | Value |
|---|---|
| Date | 2025-11-06 |
| Author | Tobias Renquist |
| Cause | Customer action by kilnworth-retail: a job that rewrote every row of its largest table in one transaction, against the limits in the service guide |

## Summary

A customer's job filled the log volume that all databases of the us-east pool share. The pool was down for eight and
a quarter hours.

## What happened

At 11:50 on 27 October, Kilnworth Retail started a job that rewrote 2.1 billion rows of a stock table in a single
transaction. The service guide asks customers to split such jobs into batches of a million rows. The log couldn't be
trimmed while the transaction was open, and the shared volume was full at 13:05.

## Why it took so long

The volume can't grow while the pool is online, and after the restart the databases had to replay the whole log. We
had never measured the speed of a replay of that size.

## Who was affected

Every customer in the pool. Kilnworth has confirmed the job and has since split it. The other customers in the pool
had no part in it.

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | us-east | outage | 2025-10-27 13:05 | 2025-10-27 21:20 | all |

## Lessons

- Give each customer a log volume of its own
- Cancel a transaction that holds more than 200 GB of log
