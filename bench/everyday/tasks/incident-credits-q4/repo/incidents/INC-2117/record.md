# INC-2117: Object Storage unavailable in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-11-05 11:08 UTC |
| Lead | Marek Olufsen (Richmond) |
| Cause | Power feed lost in one hall, with too few metadata nodes left |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| objects | us-east | outage | 2025-11-05 11:06 | 2025-11-05 11:50 | all |

## Timeline (UTC)

- 11:06 One hall in Richmond loses power on its A feed. Three of five metadata nodes are in that hall, on that feed
  alone.
- 11:08 Paged. Reads and writes fail.
- 11:15 Site team confirms a tripped breaker.
- 11:27 Power back. Nodes boot.
- 11:44 Quorum is back, with a cold cache.
- 11:50 Checks green, latency normal.
- 13:00 Incident closed.

## Notes

The work planned for that evening on the same service (MW-309) went ahead at 20:00 and caused no interruption. The
nodes will move to racks with two feeds in January.

## Follow-up

- Spread the metadata nodes over three halls
- List every node with a single feed
