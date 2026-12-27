# Service agreement BC-0463: Ivorsund Shipping ASA

| Field | Value |
|---|---|
| Customer | Ivorsund Shipping ASA, Ålesund |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2024-07-02 |
| Plan | Enterprise |
| Customer's code | `ivorsund-shipping` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Message Queues (`queues`) | Tampere (`eu-north`) | 2024-08-01 | open | EUR 1,530.00 |
| Managed Postgres (`postgres`) | Tampere (`eu-north`) | 2024-08-01 | open | EUR 3,725.00 |

## 2. What the customer uses the services for

Ivorsund Shipping runs forty-two coastal freighters. Each ship sends its position and engine data to Message Queues
over a satellite link that drops slow connections. The shore office plans crews and cargo in Managed Postgres.

## 3. Service levels and credits

The customer is on the Enterprise plan, with the targets and credits of the service credit policy.

A slow service cuts the ships' links. So degraded minutes count as downtime for this customer, at half their length,
on both of its services: a degraded minute is half a minute of downtime.

## 4. Fees and invoices

We invoice on the third working day of each month for the month before. The customer pays within thirty days, by
bank transfer.

List prices can change once a year, on 1 January, with two months' notice. A rise of more than 5% gives the customer
the right to end the agreement on that day.

Service credits are the customer's only remedy for an outage, unless we caused it on purpose or by gross neglect.

## 5. Support

Outages are answered within 15 minutes. The customer's control room has a direct line to our shift lead.

## 6. Data

Crew lists hold passport numbers, in a schema that only the customer's own accounts can read.

## 7. Satellite links

We keep a connection open for up to 40 minutes without traffic, which is longer than usual, and don't charge for
messages that a ship sends twice.

## 8. Term

Three years from 1 August 2024.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Halvard Ivorsund | Fleet IT director | Ivorsund Shipping ASA |
| Marit Kvalheim | Operations manager | Ivorsund Shipping ASA |
| Marek Olufsen | Account engineer | Brackwater Cloud |
