# Service agreement BC-0195: Dovrelake Health AS

| Field | Value |
|---|---|
| Customer | Dovrelake Health AS, Hamar |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2023-01-09 |
| Plan | Enterprise |
| Customer's code | `dovrelake-health` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Managed Postgres (`postgres`) | Tampere (`eu-north`) | 2023-02-01 | open | EUR 5,400.00 |
| Object Storage (`objects`) | Tampere (`eu-north`) | 2023-02-01 | open | EUR 1,320.00 |

## 2. What the customer uses the services for

Dovrelake Health runs eleven clinics and a night line for patients. Patient records are in Managed Postgres in
eu-north, and scans go to Object Storage in the same region. Doctors on the night line open scans around the clock.
They have a copy of the records for the hours when the database is down, but none of the scans.

## 3. Service levels and credits

The customer is on the Enterprise plan, with a named engineer.

Because the night line has no quiet hour, planned maintenance on Object Storage is not taken out of the downtime: an
outage during it counts like any other, whenever it was announced. For Managed Postgres the maintenance rules of the
service credit policy apply unchanged.

Targets and credits are those of the policy.

## 4. Fees and invoices

We invoice on the third working day of each month for the month before. The customer pays within thirty days, by
bank transfer.

List prices can change once a year, on 1 January, with two months' notice. A rise of more than 5% gives the customer
the right to end the agreement on that day.

Service credits are the customer's only remedy for an outage, unless we caused it on purpose or by gross neglect.

## 5. Support

An engineer who knows the customer's set-up answers within 15 minutes at any hour. We meet every quarter to go
through incidents and plans.

## 6. Data

Patient records are health data. They are encrypted with keys that the customer holds, and our staff can't read
them. An audit by the customer or its regulator is possible with ten days' notice.

## 7. Exit

At the end of the agreement we hand over all data in open formats within thirty days and delete our copies sixty
days after that. We confirm the deletion in writing.

## 8. Term

Three years from 1 February 2023. The parties talk about the next term six months before the end.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Ingunn Solberg-Vik | Chief Information Officer | Dovrelake Health AS |
| Arve Nesheim | Head of Clinical Systems | Dovrelake Health AS |
| Petra Lindqvist-Aho | Account engineer | Brackwater Cloud |
