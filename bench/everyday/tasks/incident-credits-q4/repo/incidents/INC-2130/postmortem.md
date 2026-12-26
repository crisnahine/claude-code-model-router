# Postmortem of INC-2130

| Field | Value |
|---|---|
| Date | 2025-12-12 |
| Author | Petra Lindqvist-Aho |
| Cause | A defect in our brokers with very large message headers |

## Summary

One message with a 4 MB header stopped every broker in us-east, and again at each restart.

## What happened

A customer's client library wrote a stack trace into a message header. That is allowed: our documentation sets no
limit for headers. The brokers reserve a fixed buffer for them and stop when it is too small. The message was copied
to all replicas before the first broker stopped, so each of them failed at the same place.

## Whose fault it was

Ours. The customer did nothing that the documentation forbids, and a broker must not stop because of one message.

## What we changed

The brokers now refuse headers over 256 KB with an error for the sender, and the documentation says so.

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | us-east | outage | 2025-12-03 18:00 | 2025-12-03 22:40 | all |

## Lessons

- Test the brokers with malformed and oversized messages
- Skip a message that can't be read, and report it
