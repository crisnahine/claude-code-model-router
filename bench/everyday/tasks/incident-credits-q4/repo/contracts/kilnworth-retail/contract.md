# Service agreement BC-0311: Kilnworth Retail Corp.

| Field | Value |
|---|---|
| Customer | Kilnworth Retail Corp., Columbus |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2023-10-09 |
| Plan | Standard |
| Customer's code | `kilnworth-retail` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Message Queues (`queues`) | Richmond (`us-east`) | 2023-11-01 | open | EUR 2,640.00 |
| Managed Postgres (`postgres`) | Richmond (`us-east`) | 2023-11-01 | open | EUR 4,125.00 |

## 2. What the customer uses the services for

Kilnworth Retail has 160 shops for kitchenware. Tills send each sale to Message Queues in us-east, and stock levels
are kept in Managed Postgres. Friday and Saturday bring more than half of the week's messages.

## 3. Service levels and credits

The customer is on the Standard plan. The service credit policy applies with one change: the credit for a
subscription is never more than 20% of its base fee for the month.

## 4. Fees and invoices

The base fee and the usage of a month are on one invoice, sent early in the next month to Owen Birtwhistle. It's due
in 14 days.

We may adjust the fees on each anniversary of the agreement, by the change in the consumer price index at most.

We settle service credits once a quarter, with a credit note for each customer.

## 5. Support

Support at all hours for outages, with a first answer within 30 minutes. From 15 November to 2 January we make no
change to the customer's own configuration unless it asks for one.

## 6. Data

Sales messages hold no card numbers. The customer has confirmed this in writing, and we may refuse messages that do.

## 7. Rebates

The parties may agree on a rebate for a single month, for example after a project. It's shown as a discount line on
that month's invoice.

## 8. Term

Two years from 1 November 2023, renewed in 2025 for two more.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Marguerite Haldane | Director of Store Systems | Kilnworth Retail Corp. |
| Owen Birtwhistle | Database lead | Kilnworth Retail Corp. |
| Sunniva Drexel | Account engineer | Brackwater Cloud |
