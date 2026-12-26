# INC-2112: Managed Postgres in us-east unavailable

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-10-27 13:09 UTC |
| Lead | Tobias Renquist (storage) |
| Cause | Under investigation. See the postmortem. |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | us-east | outage | 2025-10-27 13:05 | 2025-10-27 21:20 | all |

## Timeline (UTC)

- 13:05 Databases in us-east stop accepting writes, then connections.
- 13:09 Paged. The shared log volume is full.
- 13:30 Log volume can't be extended online. Pool taken offline to add space.
- 15:10 Volume extended, but recovery has to replay 1.9 TB of log.
- 18:45 Replay at 70 percent.
- 20:55 Replay done. Consistency checks begin.
- 21:20 Pool open to all customers again.
- 22:30 Incident closed.

## Notes

All customers of Managed Postgres in us-east share the pool and were down for the same time. Something wrote log at
forty times the usual rate from 11:50 on. Which database it was, and why, is for the postmortem.

## Follow-up

- Write the postmortem
- Alert when the log volume is 60 percent full
