# Service agreement BC-0288: Bramholt Foods A/S

| Field | Value |
|---|---|
| Customer | Bramholt Foods A/S, Aarhus |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2023-08-14 |
| Plan | Standard |
| Customer's code | `bramholt-foods` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Message Queues (`queues`) | Rotterdam (`eu-west`) | 2023-09-01 | open | EUR 1,260.00 |
| Managed Postgres (`postgres`) | Rotterdam (`eu-west`) | 2023-09-01 | open | EUR 2,450.00 |

## 2. What the customer uses the services for

Bramholt Foods makes chilled ready meals for supermarkets in four countries. Orders from the chains arrive as
messages, up to 700 a second between 04:00 and 07:00, and go from Message Queues to a planning database in Managed
Postgres.

## 3. Service levels and credits

The customer is on the Standard plan. The service credit policy applies as it stands.

The customer may ask for a report on availability once a quarter. The report has no effect on credits.

## 4. Fees and invoices

We invoice on the third working day of each month for the month before. The customer pays within thirty days, by
bank transfer.

We may adjust the fees on each anniversary of the agreement, by the change in the consumer price index at most.

Service credits are the customer's only remedy for an outage, unless we caused it on purpose or by gross neglect.

## 5. Support

Support by telephone and portal at all hours for outages, and on working days for everything else. A first answer on
an outage comes within 30 minutes.

## 6. Data

No personal data goes through the queues. The planning database holds names and shifts of staff, which the customer
deletes after thirteen months.

## 7. Order window

We don't plan maintenance on the customer's services between 03:00 and 08:00 on working days if it can be avoided.
This is a wish we try to meet and changes neither the maintenance rules nor the credits.

## 8. Term

The first term was one year. Since then the agreement goes on until either party ends it with three months' notice.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Mette Skovgaard-Lund | Head of Operations | Bramholt Foods A/S |
| Rasmus Thygesen | Platform lead | Bramholt Foods A/S |
| Sunniva Drexel | Account engineer | Brackwater Cloud |
