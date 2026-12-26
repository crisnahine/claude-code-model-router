# Service agreement BC-0450: Larkspire Bank AG

| Field | Value |
|---|---|
| Customer | Larkspire Bank AG, Winterthur |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2024-04-08 |
| Plan | Enterprise |
| Customer's code | `larkspire-bank` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Managed Postgres (`postgres`) | Rotterdam (`eu-west`) | 2024-05-01 | open | EUR 8,900.00 |
| Object Storage (`objects`) | Rotterdam (`eu-west`) | 2024-05-01 | open | EUR 3,600.00 |

## 2. What the customer uses the services for

Larkspire Bank keeps the ledger of its savings accounts in Managed Postgres and its statements in Object Storage,
both in eu-west. The ledger closes every night at 23:30 UTC, and statements go out on the first working day of a
month.

## 3. Service levels and credits

The customer is on the Enterprise plan with an availability target of 99.95% for each subscription. In place of the
table in the service credit policy, this one applies:

| Availability in the month | Credit, as a share of the base fee |
|---|---|
| 99.95% or more | none |
| 99.9% or more, but below 99.95% | 10% |
| 99.5% or more, but below 99.9% | 20% |
| Below 99.5% | 40% |

Everything else is as in the policy, the maintenance rules among it.

## 4. Fees and invoices

Invoices go out by the fifth of the month and cover the services of the month before. They are due in 14 days. Late
payments bear interest at the legal rate.

Fees are fixed for the current term. New subscriptions are charged at the list price of the day they are ordered.

Service credits are the customer's only remedy for an outage, unless we caused it on purpose or by gross neglect.

## 5. Support

A team of three engineers knows the customer's set-up, and one of them is always on call. The bank tests the alarm
path twice a year.

## 6. Data

Bank secrecy applies. All data is encrypted with the customer's keys, and no data leaves the site in Rotterdam.

## 7. Regulator

The bank's regulator may ask us for reports directly. We tell the bank of each such request on the same day, unless
the law forbids it.

## 8. Term

Four years from 1 May 2024, with a review of prices after two.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Beat Zellweger-Roth | Head of IT Operations | Larkspire Bank AG |
| Corinne Amstad | Supplier management | Larkspire Bank AG |
| Odile Marchetti | Account engineer | Brackwater Cloud |
