# Services and regions

The codes are the ones used in invoices, claims, incident records and maintenance notices.

## Services

| Code | Name | What it is | How we watch it |
|---|---|---|---|
| `objects` | Object Storage | Stores files of any size under a key | A small file is written, read and deleted every minute |
| `queues` | Message Queues | Takes messages from publishers and keeps them until consumers have read them | A message is published and read every 30 seconds |
| `postgres` | Managed Postgres | Databases that we run, back up and upgrade | A connection is opened and a row written every minute |
| `edge` | Edge Delivery | Serves files from points of presence close to the visitor | The share of failed requests, over fifteen minutes |

Managed Postgres customers of a region share a pool of hosts and storage, so an outage mostly reaches all of them. Message
Queues are placed on pairs of brokers by customer. Object Storage and Edge Delivery have no fixed place for a customer.

## Regions

| Code | Site | Opened | Services |
|---|---|---|---|
| `eu-west` | Rotterdam | 2019 | all |
| `eu-north` | Tampere | 2021 | all but Edge Delivery |
| `us-east` | Richmond | 2022 | all |

## Words

- **Outage**: requests to the service fail. **Degraded**: they succeed, but slowly.
- **Severity** says how we staff an incident, from SEV-1 (everybody needed) to SEV-3 (the shift alone). It has no meaning for
  service credits.
- **Lead**: the person who runs the response to an incident.
