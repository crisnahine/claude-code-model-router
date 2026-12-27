# INC-2110: Message Queues slow, then down, in eu-north

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-10-22 08:20 UTC |
| Lead | Petra Lindqvist-Aho (Tampere) |
| Cause | Failing disk on the leader of the metadata quorum |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | eu-north | degraded | 2025-10-22 08:00 | 2025-10-22 12:10 | all |
| queues | eu-north | outage | 2025-10-22 12:10 | 2025-10-22 12:34 | all |

## Timeline (UTC)

- 08:00 Publish latency in eu-north climbs from 9 ms to more than 2 seconds. Messages still get through.
- 08:20 Latency alert. Incident opened as degraded service.
- 09:05 Consumers catch up slowly. Two customers report delays, no errors.
- 10:40 The leader's disk shows retries. Spare ordered from the store in Tampere.
- 12:10 The disk fails outright and the quorum doesn't elect a new leader. Publishing stops.
- 12:22 Failed node fenced off by hand.
- 12:34 New leader elected. Publishing and consuming work again at normal speed.
- 14:00 Disk replaced. Incident closed.

## Notes

For four hours the service was slow and for 24 minutes it was gone. The impact table keeps the two apart, because
most contracts treat them differently.

## Follow-up

- Move leadership away from a node whose disk retries
- Test the election with a disk that hangs instead of failing
