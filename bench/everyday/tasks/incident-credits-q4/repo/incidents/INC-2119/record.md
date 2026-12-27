# INC-2119: Partitions out of step in us-east after INC-2118

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-11-07 04:24 UTC |
| Lead | Sunniva Drexel (Rotterdam) |
| Cause | Replicas had to be rebuilt after the network flood |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | us-east | outage | 2025-11-07 04:20 | 2025-11-07 05:30 | all |

## Timeline (UTC)

- 04:20 First brokers are back, but the replicas of most partitions disagree about the last message. Publishing to
  them is refused.
- 04:24 Opened as an incident of its own, to give it a second team.
- 04:41 Decision to rebuild replicas from the leader instead of comparing them.
- 05:12 Half of the partitions rebuilt.
- 05:30 All partitions rebuilt. Publishing works for every customer.
- 06:20 Spot checks on 40 queues find no message lost. Closed.

## Notes

We keep a record of its own for this, because the cause and the repair have little in common with those of INC-2118.

## Follow-up

- Automate the rebuild from the leader
- Practise it twice a year
