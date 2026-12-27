# INC-2127: Object Storage slow in eu-west

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-3 |
| Opened | 2025-11-27 09:25 UTC |
| Lead | Sunniva Drexel (Rotterdam) |
| Cause | Rebalancing after new storage nodes were added |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| objects | eu-west | degraded | 2025-11-27 09:00 | 2025-11-27 14:00 | all |

## Timeline (UTC)

- 09:00 Twelve new storage nodes join in Rotterdam. Data starts to move to them.
- 09:25 Latency alert: reads take 400 ms instead of 60 ms.
- 09:50 Rebalancing slowed down to half. Latency improves a little.
- 11:30 No failed requests. Two customers ask about slow downloads.
- 14:00 Rebalancing done. Latency normal.
- 14:20 Closed.

## Notes

All requests were answered, only slower. Rebalancing will be run at night from now on.

## Follow-up

- Rebalance between 22:00 and 05:00
- Start at a quarter of the speed
