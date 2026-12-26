# INC-2124: Edge Delivery errors in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-11-21 15:03 UTC |
| Lead | Marek Olufsen (Richmond) |
| Cause | Cache nodes ran out of memory after a purge |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| edge | us-east | outage | 2025-11-21 15:00 | 2025-11-21 15:58 | all |

## Timeline (UTC)

- 15:00 A purge of the whole cache is run instead of a purge of one path. Every request goes to the origins.
- 15:03 Error rate alert for us-east. Nodes run out of memory and restart in a loop.
- 15:18 Traffic limit put in front of the origins.
- 15:35 Nodes stay up. Caches fill.
- 15:58 Error rate back to normal.
- 16:40 Closed.

## Notes

All customers with Edge Delivery in us-east got errors. The purge came from our own support tool, where the field
for the path may be left empty.

## Follow-up

- Refuse a purge without a path
- Ask for a second person for a purge of everything
