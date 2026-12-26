# INC-2136: Some queues in eu-west unavailable

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-12-16 14:35 UTC |
| Lead | Sunniva Drexel (Rotterdam) |
| Cause | One broker pair stopped by a full disk |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | eu-west | outage | 2025-12-16 14:32 | 2025-12-16 14:52 | bramholt-foods, eskdene-travel |

## Timeline (UTC)

- 14:32 Brokers 7 and 8 stop: their disks are full.
- 14:35 Paged. Queues with their leader on another pair work as usual.
- 14:39 Placement list shows two customers with queues on this pair.
- 14:46 Old segments removed.
- 14:52 Both brokers back. The two customers can publish and consume again.
- 15:30 Closed.

## Notes

Queues are placed on broker pairs by customer, so this one reached only the customers named in the impact table. We
checked the traffic of the others: no gap.

## Follow-up

- Alert at 80 percent disk use per broker and not per cluster
