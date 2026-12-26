# INC-2130: Message Queues down in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-12-03 18:02 UTC |
| Lead | Petra Lindqvist-Aho (Tampere) |
| Cause | Under investigation. See the postmortem. |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | us-east | outage | 2025-12-03 18:00 | 2025-12-03 22:40 | all |

## Timeline (UTC)

- 18:00 Brokers in us-east stop one after the other within two minutes.
- 18:02 Paged.
- 18:20 Brokers restart and stop again while they read their logs.
- 19:10 A message with a header of 4 MB found at the point where each broker stops.
- 20:05 Fix that skips such headers built and tested on a copy.
- 21:30 Fixed version on the first three brokers. They stay up.
- 22:40 All brokers up. Publishing and consuming normal.
- 23:30 Closed.

## Notes

The outage hit in the evening peak on the east coast. Status page updates went out every 30 minutes.

## Follow-up

- Write the postmortem
- Limit the size of headers at the gateway
