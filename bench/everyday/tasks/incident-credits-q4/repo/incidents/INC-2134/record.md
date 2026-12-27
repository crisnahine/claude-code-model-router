# INC-2134: Message Queues down in eu-west

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-12-11 09:12 UTC |
| Lead | Odile Marchetti (Rotterdam) |
| Cause | Load balancer lost its list of brokers |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | eu-west | outage | 2025-12-11 09:10 | 2025-12-11 09:50 | all |

## Timeline (UTC)

- 09:10 The load balancer in front of the eu-west brokers restarts and comes up with an empty list.
- 09:12 Paged. No client can connect.
- 09:20 The team first suspects the broker upgrade of MW-311, but that work isn't being done today.
- 09:33 Empty list found. The service that fills it had been stopped the day before.
- 09:44 Service started. List fills.
- 09:50 Clients connect. Checks green.
- 10:30 Closed.

## Notes

Messages in the queues were safe. Customers whose clients give up after ten minutes had to restart them.

## Follow-up

- Keep the last good list on disk
- Refuse to start with an empty list
