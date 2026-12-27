# INC-2137: Edge Delivery down

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-12-18 07:24 UTC |
| Lead | Petra Lindqvist-Aho (Tampere) |
| Cause | Under investigation. See the postmortem. |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| edge | eu-west | outage | 2025-12-18 07:20 | 2025-12-18 11:20 | all |
| edge | us-east | outage | 2025-12-18 07:20 | 2025-12-18 11:20 | all |

## Timeline (UTC)

- 07:20 Alerts for the points of presence in eu-west and us-east within the same minute.
- 07:24 Incident opened for both regions.
- 07:50 The shared configuration store is overloaded. Nodes that restart can't load their configuration.
- 08:40 Store moved to larger machines, without effect.
- 10:05 A query without a limit found, sent by every node each second since last night's release.
- 10:30 Release rolled back in us-east, then in eu-west.
- 11:20 Both regions normal.
- 12:15 Closed. The impact table was filled in from the alerts.

## Notes

We treated the two regions as one incident because the alerts came together. How far each of them was really
affected has to be checked against the request logs.

## Follow-up

- Write the postmortem
- Check the impact on each region against the request logs
