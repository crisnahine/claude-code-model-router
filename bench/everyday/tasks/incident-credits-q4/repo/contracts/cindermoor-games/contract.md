# Service agreement BC-0439: Cindermoor Games Ltd

| Field | Value |
|---|---|
| Customer | Cindermoor Games Ltd, Leeds |
| Provider | Brackwater Cloud B.V., Rotterdam |
| Signed | 2024-05-21 |
| Plan | Standard |
| Customer's code | `cindermoor-games` |

## 1. Subscriptions

As of 2 February 2026, with every subscription that was active at any time since the agreement began:

| Service | Region | First day | Last day | Base fee per month |
|---|---|---|---|---|
| Edge Delivery (`edge`) | Rotterdam (`eu-west`) | 2024-06-01 | open | EUR 3,150.00 |
| Edge Delivery (`edge`) | Richmond (`us-east`) | 2024-06-01 | open | EUR 3,150.00 |
| Message Queues (`queues`) | Richmond (`us-east`) | 2024-11-01 | open | EUR 1,875.00 |

## 2. What the customer uses the services for

Cindermoor Games sends game patches to players through Edge Delivery in both regions. Message Queues in us-east
carry the events of its match server. A patch day moves up to 140 TB in six hours.

## 3. Service levels and credits

The customer is on the Standard plan, and the service credit policy applies to Message Queues as it stands.

For Edge Delivery the parties agreed on a lower price and, in return, on another service level. The availability
target for each Edge Delivery subscription is 99.5% per calendar month. In a month below that target the credit is
10% of the base fee, however low the availability was. In all else the policy applies to Edge Delivery too.

## 4. Fees and invoices

Invoices go out by the fifth of the month and cover the services of the month before. They are due in 45 days. Late
payments bear interest at the legal rate.

List prices can change once a year, on 1 January, with two months' notice. A rise of more than 5% gives the customer
the right to end the agreement on that day.

We settle service credits once a quarter, with a credit note for each customer.

## 5. Support

Support at all hours. On patch days that the customer announces a week ahead, an engineer of ours joins the
customer's channel from two hours before the release.

## 6. Data

Edge Delivery logs hold the addresses of players. We keep them for seven days and hand them to the customer on
request.

## 7. Traffic

Edge traffic is charged per terabyte in steps, from 9 euros for the first 400 TB down to 4 euros above 800 TB. The
steps are counted over both regions together.

## 8. Term

Two years from 1 June 2024, then from year to year. Notice is two months before the end of a year.

## 9. Contacts

| Name | Role | Side |
|---|---|---|
| Isla Penhallow | Director of Online | Cindermoor Games Ltd |
| Dev Harkness | Lead engineer | Cindermoor Games Ltd |
| Petra Lindqvist-Aho | Account engineer | Brackwater Cloud |
