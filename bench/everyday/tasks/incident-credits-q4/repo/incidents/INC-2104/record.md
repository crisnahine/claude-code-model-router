# INC-2104: Managed Postgres in eu-west down longer than planned

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-10-08 05:02 UTC |
| Lead | Tobias Renquist (storage) |
| Cause | Storage migration in MW-301 ran over its window |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | eu-west | outage | 2025-10-08 01:10 | 2025-10-08 05:40 | all |

## Timeline (UTC)

- 01:00 Work on MW-301 begins: moving the primaries to the new storage controllers.
- 01:10 Databases go offline as planned. Customers see refused connections.
- 03:25 Copy of the largest volume runs at a third of the rehearsed speed. The team decides to go on, since going
  back takes as long.
- 05:00 Announced window ends. Two of three pools are still copying.
- 05:02 Incident opened because the work is over time.
- 05:28 Last volume copied and verified.
- 05:40 All databases accept connections again.
- 06:15 Replicas caught up. Incident closed.

## Notes

The impact row covers the whole time the databases were offline, from the first minute of the planned work to the
last. The rehearsal had used a volume that was mostly empty, which is why the copy looked so fast.

## Follow-up

- Rehearse storage moves on a volume at real fill level
- Set a point in each runbook after which work is rolled back
