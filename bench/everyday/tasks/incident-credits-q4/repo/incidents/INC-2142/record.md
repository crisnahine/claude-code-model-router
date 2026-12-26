# INC-2142: Message Queues slow, then down, in eu-north

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-12-22 19:15 UTC |
| Lead | Petra Lindqvist-Aho (Tampere) |
| Cause | Broker replacement in MW-313 |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | eu-north | degraded | 2025-12-22 19:30 | 2025-12-22 21:00 | all |
| queues | eu-north | outage | 2025-12-22 21:00 | 2025-12-22 21:30 | all |

## Timeline (UTC)

- 19:15 Record opened ahead of the work.
- 19:30 First old broker taken out. The others are slower with its share, but take every message.
- 20:40 Four of five brokers replaced.
- 21:00 The last broker holds the leader. Publishing stops when it's taken out, as the notice said it could.
- 21:30 New leader elected on the new hardware. Publishing works, latency normal.
- 21:45 Work closed, inside its window.

## Notes

The disks of this cluster had the fault that caused INC-2110, and the vendor told us on 19 December that more
failures were likely. That is why the work couldn't wait until January.

## Follow-up

- Ask the vendor for the serial numbers of all disks with the fault
