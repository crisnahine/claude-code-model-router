# INC-2107: Edge Delivery errors in eu-west

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-2 |
| Opened | 2025-10-14 10:14 UTC |
| Lead | Sunniva Drexel (Rotterdam) |
| Cause | Under investigation. See the postmortem. |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| edge | eu-west | outage | 2025-10-14 10:12 | 2025-10-14 10:51 | all |

## Timeline (UTC)

- 10:12 Error rate alert for the eu-west points of presence.
- 10:14 Incident opened. Every request for a cached file gets a 502.
- 10:22 A routing table pushed this morning is suspected. The push log shows one for eu-west.
- 10:37 Roll-back of the routing table starts.
- 10:51 Error rate back to normal in every point of presence.
- 11:20 Incident closed, times above taken from the alert.

## Notes

A maintenance window for the us-east points of presence (MW-304) was open at the same time. It is another region,
with other machines and another team, and had no part in this.

## Follow-up

- Write the postmortem
- Find out when the first requests failed
