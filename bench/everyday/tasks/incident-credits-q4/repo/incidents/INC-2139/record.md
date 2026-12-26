# INC-2139: Object Storage in eu-north offline for network work

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-3 |
| Opened | 2025-12-20 22:45 UTC |
| Lead | Tobias Renquist (storage) |
| Cause | Planned network work, MW-312 |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| objects | eu-north | outage | 2025-12-20 23:12 | 2025-12-21 00:14 | all |

## Timeline (UTC)

- 22:45 Record opened ahead of the work.
- 23:12 Object Storage in eu-north cut off from the network, as planned.
- 23:55 New core switches in place.
- 00:14 Service back on the network. Checks green.
- 00:40 Work closed, inside its window.

## Notes

Managed Postgres and Message Queues in Tampere stayed up: their racks were moved to the new switches in October.

## Follow-up

- None
