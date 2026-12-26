# INC-2121: Managed Postgres down in eu-north

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-11-12 03:13 UTC |
| Lead | Petra Lindqvist-Aho (Tampere) |
| Cause | Fail-over that waited for a node that was gone |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | eu-north | outage | 2025-11-12 03:10 | 2025-11-12 04:25 | all |

## Timeline (UTC)

- 03:10 The host of the primary databases in eu-north crashes with a memory fault.
- 03:13 Paged. The automatic fail-over has started but hangs.
- 03:31 The fail-over waits for the dead host to confirm that it is dead.
- 03:50 Host cut off from power at the site.
- 04:08 Fail-over goes on. Replicas promoted.
- 04:25 All databases accept connections.
- 05:00 Closed.

## Notes

Commits from the last second before the crash were on the replicas already. The storage work planned for the next
night (MW-307) was put off, since the region had no spare host until a new one was installed.

## Follow-up

- Give the fail-over a time limit
- Keep two spare hosts in Tampere
