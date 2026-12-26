# Postmortem of INC-2107

| Field | Value |
|---|---|
| Date | 2025-10-23 |
| Author | Sunniva Drexel |
| Cause | A routing table built for another region |

## Summary

Edge Delivery in eu-west answered every request with an error on the morning of 14 October. The request logs show
that this began nine minutes before our alert did.

## What happened

The routing tables of all regions are built from one template. On 14 October the build for eu-west took its list of
origins from the wrong branch, and the push at 10:03 sent all traffic to addresses that don't answer. The first
failed request in the logs is from 10:03:04, and from then on no request succeeded until the roll-back reached the
nodes at 10:51.

## Why the alert was late

The error rate alert looks at an average over fifteen minutes. With a quiet morning before it, the average took nine
minutes to pass its limit. The record's start time came from the alert and was wrong.

## What went well

The push log pointed at the cause within ten minutes, and the roll-back worked at the first attempt.

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| edge | eu-west | outage | 2025-10-14 10:03 | 2025-10-14 10:51 | all |

## Lessons

- Take the start of an incident from the request logs, not from the alert
- Compare a new table with the one it replaces before a push
