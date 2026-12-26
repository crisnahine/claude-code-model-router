# INC-2118: Message Queues down in us-east

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-11-07 02:04 UTC |
| Lead | Sunniva Drexel (Rotterdam) |
| Cause | Network loop after a switch was replaced |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | us-east | outage | 2025-11-07 02:00 | 2025-11-07 04:50 | all |

## Timeline (UTC)

- 02:00 A replaced switch in Richmond is put back in service. The broker network floods.
- 02:04 Paged: brokers lose each other and stop taking messages.
- 02:25 Switch taken out again. The flood goes on, so the loop is somewhere else.
- 03:40 A second cable between two racks found that isn't in the plan.
- 03:52 Cable pulled. Network quiet.
- 04:20 Brokers elect leaders. A few partitions report that they are out of step: opened as INC-2119.
- 04:50 Every broker reachable and publishing accepted, but for what INC-2119 covers.
- 05:10 Closed. Work goes on in INC-2119.

## Notes

See INC-2119 for what followed. The second cable had been there since the racks were built, and no plan showed it.

## Follow-up

- Turn on loop protection on the broker network
- Check the cable plan of both halls
