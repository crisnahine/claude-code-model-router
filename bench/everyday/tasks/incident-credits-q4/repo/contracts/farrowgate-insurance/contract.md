# Service agreement BC-0163: Farrowgate Insurance plc

| Field | Value |
|---|---|
| Customer | Farrowgate Insurance plc, Dublin |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2022-09-05 |
| Plan | Enterprise |
| Customer's code | `farrowgate-insurance` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Managed Postgres (`postgres`) | Rotterdam (`eu-west`) | 2022-10-01 | open | EUR 6,200.00 |
| Object Storage (`objects`) | Rotterdam (`eu-west`) | 2022-10-01 | open | EUR 2,180.00 |
| Message Queues (`queues`) | Rotterdam (`eu-west`) | 2024-01-01 | open | EUR 1,640.00 |

## 2. What the customer uses the services for

Farrowgate Insurance keeps its policy register in Managed Postgres and scanned claims in Object Storage. Since
January 2024 it also takes claims from brokers through Message Queues. Its regulator asks for advance notice of
every change that can stop the register.

## 3. Service levels and credits

The customer is on the Enterprise plan. Targets and credits are those of the service credit policy.

The customer has to tell its regulator of planned work in advance. So, for this customer, maintenance on any of its
services counts as planned only if we announced the window at least ten days (240 hours) before its start, instead
of the time in the maintenance rules.

## 4. Fees and invoices

Invoices go out by the fifth of the month and cover the services of the month before. They are due in 14 days. Late
payments bear interest at the legal rate.

We may adjust the fees on each anniversary of the agreement, by the change in the consumer price index at most.

We settle service credits once a quarter, with a credit note for each customer.

## 5. Support

Outages are answered within 15 minutes at any hour. The customer names up to six persons who can open a request of
the highest priority.

## 6. Data

Claims can hold health data. Access by our staff is logged, and the customer gets the log each month.

## 7. Audit

The customer's internal auditors may visit the Rotterdam site once a year. We answer the regulator's questions about
our services within five working days.

## 8. Term

The second term runs from 1 October 2024 to 30 September 2027.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Siobhan Tarrant | Head of Technology Risk | Farrowgate Insurance plc |
| Colm Devereux | Infrastructure manager | Farrowgate Insurance plc |
| Odile Marchetti | Account engineer | Brackwater Cloud |
