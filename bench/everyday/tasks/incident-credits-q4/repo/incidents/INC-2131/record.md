# INC-2131: Managed Postgres in eu-west down longer than planned

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-12-06 21:00 UTC |
| Lead | Tobias Renquist (storage) |
| Cause | Upgrade in MW-310 ran over its window |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| postgres | eu-west | outage | 2025-12-06 21:10 | 2025-12-07 01:35 | all |

## Timeline (UTC)

- 21:00 Record opened ahead of MW-310, the upgrade of all databases to the next minor version.
- 21:10 Databases taken offline.
- 22:45 Two thirds upgraded.
- 00:30 One database fails its check after the upgrade. An extension is missing in the new image.
- 01:00 Image rebuilt with the extension.
- 01:35 Last database upgraded and online.
- 02:10 Closed.

## Notes

All databases of the region were held back until the last one had passed, because the pool shares its connection
layer.

## Follow-up

- List the extensions in use before an upgrade
- Bring databases online one by one
