# INC-2133: Object Storage unavailable in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-12-09 13:27 UTC |
| Lead | Marek Olufsen (Richmond) |
| Cause | Clock drift broke request signatures |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| objects | us-east | outage | 2025-12-09 13:25 | 2025-12-09 14:55 | all |

## Timeline (UTC)

- 13:25 All signed requests in us-east are refused with `request time too skewed`.
- 13:27 Paged.
- 13:45 Clocks of the request routers are 16 minutes behind. The time servers had been swapped that morning.
- 14:10 Old time servers back. The routers correct their clocks only in small steps.
- 14:35 Routers restarted in groups with the right time.
- 14:55 All requests accepted again.
- 15:40 Closed.

## Notes

Links that need no signature went on working, but uploads, listings and private downloads all failed, which we count
as an outage.

## Follow-up

- Alert on clock drift over 30 seconds
- Swap time servers one at a time
