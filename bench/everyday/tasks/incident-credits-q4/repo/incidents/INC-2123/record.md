# INC-2123: Managed Postgres in eu-north offline for storage work

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-3 |
| Opened | 2025-11-20 01:50 UTC |
| Lead | Tobias Renquist (storage) |
| Cause | Planned storage work, MW-307 |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | eu-north | outage | 2025-11-20 02:05 | 2025-11-20 04:45 | all |

## Timeline (UTC)

- 01:50 Record opened ahead of the work, as for every planned interruption.
- 02:05 Databases taken offline.
- 02:20 Snapshot of all volumes done.
- 03:35 Volumes moved to the new controllers.
- 04:20 Checks of the moved volumes done.
- 04:45 Databases online.
- 05:15 Work closed, inside its window.

## Notes

The work went as rehearsed on fuller volumes, which was the lesson from INC-2104. The interruption was shorter than
the window in the notice.

## Follow-up

- None
