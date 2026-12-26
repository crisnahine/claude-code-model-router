# INC-2141: Managed Postgres down in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-12-31 23:18 UTC |
| Lead | Marek Olufsen (Richmond) |
| Cause | Connection layer blocked by a lock |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | us-east | outage | 2025-12-31 23:15 | 2026-01-01 00:40 | all |

## Timeline (UTC)

- 23:15 New connections to all databases in us-east hang.
- 23:18 Paged.
- 23:36 The connection layer waits for a lock that a finished job never released.
- 00:05 Restart of the connection layer agreed on, since it drops all open sessions.
- 00:22 Restart begins.
- 00:40 Connections normal.
- 01:15 Closed. Happy new year.

## Notes

Sessions that were open at 23:15 went on until they ended, but no new one could start, so we count the service as
down. The outage ends in the new year.

## Follow-up

- Release locks when a job ends, whatever its result
- Restart the connection layer without dropping sessions
