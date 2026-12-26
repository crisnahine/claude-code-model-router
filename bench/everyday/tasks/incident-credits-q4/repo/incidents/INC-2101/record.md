# INC-2101: Message Queues down in eu-west

| Field | Value |
|---|---|
| Status | closed |
| Severity | SEV-1 |
| Opened | 2025-09-30 23:11 UTC |
| Lead | Odile Marchetti (Rotterdam) |
| Cause | Expired certificate on the broker cluster |

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| queues | eu-west | outage | 2025-09-30 23:05 | 2025-10-01 00:50 | all |

## Timeline (UTC)

- 23:05 Publishers and consumers in eu-west start to get TLS errors from every broker.
- 23:11 Synthetic publish check fails for the third time. On-call paged.
- 23:19 Broker logs show `certificate has expired` on all nine nodes. The renewal job had been failing since August.
- 23:34 First attempt to issue a new certificate is refused: the internal CA wants an approval that nobody on shift
  can give.
- 00:02 Security on-call approves. Certificates issued.
- 00:21 Rolling restart begins, three brokers at a time.
- 00:50 Last broker back. Publish and consume checks green.
- 01:30 Backlogs drained. Incident closed.

## Notes

No message was lost: publishers that retry kept their messages, and the brokers' disks were never touched. Clients
that pin the old certificate had to be told about the new chain, which support did the next morning. The incident
straddles the end of September, so finance needs to look at it for both quarters.

## Follow-up

- Alert on certificates with less than 21 days left
- Let the on-call lead approve an emergency certificate
