# INC-2126: Message Queues in eu-west reported down

| Field | Value |
|---|---|
| Status | withdrawn |
| Severity | SEV-2 |
| Opened | 2025-11-25 06:43 UTC |
| Lead | Odile Marchetti (Rotterdam) |
| Cause | Fault in our monitoring |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | eu-west | outage | 2025-11-25 06:40 | 2025-11-25 07:44 | all |

## Timeline (UTC)

- 06:40 Synthetic publish check for eu-west fails from both probes. The status page changes to "outage" by itself.
- 06:43 Paged.
- 06:55 Broker metrics show normal traffic. No customer has reported anything.
- 07:20 Probes found to use an account whose password was changed at 06:38.
- 07:44 Password updated in the probes. Checks green.
- 08:10 Record withdrawn: the service was up the whole time.

## Notes

The impact table shows what the probes reported. Brokers accepted and delivered messages without a gap, which the
traffic of all customers in that hour confirms. The status page has been corrected.

## Follow-up

- Tell probe failures of sign-in apart from failures of the service
