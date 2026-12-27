# INC-2109: Object Storage unavailable in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-10-19 16:23 UTC |
| Lead | Marek Olufsen (Richmond) |
| Cause | Metadata service ran out of file handles |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| objects | us-east | outage | 2025-10-19 16:20 | 2025-10-19 17:04 | all |

## Timeline (UTC)

- 16:20 Reads and writes in us-east begin to fail with 503.
- 16:23 Paged by the synthetic upload check.
- 16:31 All five metadata nodes refuse new connections: `too many open files`.
- 16:40 A backup tool of ours is found to open a handle per object and never close it.
- 16:46 Backup tool stopped. Handles don't come back without a restart.
- 16:58 Restart of the metadata nodes, one after the other.
- 17:04 Upload and download checks green.
- 17:40 Incident closed.

## Notes

Objects themselves were safe the whole time. Requests that failed can be sent again. Edge Delivery served what it
had in its cache, so most of its customers noticed nothing.

## Follow-up

- Limit handles per client in the metadata service
- Fix the backup tool
