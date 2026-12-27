# Postmortem of INC-2137

| Field | Value |
|---|---|
| Date | 2026-01-08 |
| Author | Petra Lindqvist-Aho |
| Cause | A release that queried the configuration store without a limit |

## Summary

Edge Delivery in eu-west was down for four hours on 18 December. In us-east it was slower than usual, but it
answered every request.

## What happened

A release on the evening of 17 December made each node read the whole configuration every second. When the morning's
traffic came, the store could no longer answer. In eu-west the nodes had been restarted at 07:15 for a certificate
change, came up without a configuration and served nothing but errors.

## The two regions

The nodes in us-east had not been restarted and went on with the configuration in their memory. The request logs
show response times of up to 900 ms there, but no more errors than on any other day. The record had both regions as
down because the alert watches the store and not the requests.

## What we changed

Nodes keep the last configuration on disk, and the store limits each client.

## Impact

| Service | Region | State | From (UTC) | To (UTC) | Customers |
|---|---|---|---|---|---|
| edge | eu-west | outage | 2025-12-18 07:20 | 2025-12-18 11:20 | all |
| edge | us-east | degraded | 2025-12-18 07:20 | 2025-12-18 11:20 | all |

## Lessons

- Fill in the impact table from the request logs
- Release to one region a day
