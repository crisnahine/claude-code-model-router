# INC-2114: Object Storage down in eu-west

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-10-31 22:53 UTC |
| Lead | Odile Marchetti (Rotterdam) |
| Cause | Bad configuration pushed to the request routers |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| objects | eu-west | outage | 2025-10-31 22:50 | 2025-11-01 01:10 | all |

## Timeline (UTC)

- 22:50 A routine push of the router configuration reaches eu-west. All requests to Object Storage fail.
- 22:53 Paged by three checks at once.
- 23:05 Push suspected and rolled back. The routers keep the bad file, because its version number is higher.
- 23:40 Version check found in the router's start script.
- 00:15 Configuration rebuilt with a higher version number and pushed to one router. It recovers.
- 00:32 Push to all routers begins.
- 01:10 Last router serves requests. Checks green.
- 02:00 Incident closed.

## Notes

The outage ran across midnight, from the last evening of October into 1 November. Nothing stored was lost. Uploads
that were under way at 22:50 were cut off and had to be started again.

## Follow-up

- Let a roll-back lower the version number
- Push to one router first and wait ten minutes
