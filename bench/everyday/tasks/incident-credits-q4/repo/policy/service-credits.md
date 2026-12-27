# Service credit policy

Version 7, in force since 1 July 2025. Owner: finance, with operations.

## 1. What we promise

A subscription is one service in one region for one customer. We promise an availability for each subscription in each
calendar month. When a subscription stays below it, the customer gets a share of that month's base fee back as a service
credit. Credits are worked out for each subscription and each month on its own.

A customer's contract goes before this policy wherever it says something else, and an amendment goes before the
contract from the day it takes effect. Everything they don't mention stays as it is here.

All times in incident records are UTC. Months begin and end at midnight UTC.

## 2. Downtime

1. **Source.** Downtime comes from incident records and from nothing else. Every interruption has a record, also one
   during planned maintenance. Where an incident has a postmortem, the impact table and the cause in the postmortem
   replace those in the record. A record with the status "withdrawn" counts for nothing.
2. **Outage and degraded.** Each row of an impact table has a state. Minutes with the state "outage" are downtime.
   Minutes with the state "degraded" are not.
3. **Counting.** A row runs from its "From" time up to its "To" time: 10:00 to 10:45 is 45 minutes. Minutes count in the
   month in which they fall.
4. **Who.** A row counts for every customer whose subscription to that service in that region was active at the time. If
   its "Customers" column names customers, it counts for those alone.
5. **Overlaps.** A minute counts once for a subscription, however many rows cover it. If one of them says "outage", the
   minute is an outage.
6. **Planned maintenance.** Minutes inside a planned maintenance window for the same service and region are taken out of
   the downtime. Minutes before or after the window stay in. `policy/maintenance-notices.md` says which windows are
   planned.
7. **The customer's own doing.** If the cause of an incident is given as "Customer action by" a customer, the incident is
   no downtime for that customer. For all others it counts.

## 3. Availability

The availability of a subscription in a month is the month's minutes less the downtime, divided by the month's minutes.
October and December have 44,640 minutes and November has 43,200.

If a subscription starts or ends during a month, only the days on which it was active count, in the month's minutes and
in the downtime. Its first and its last day both count in full.

Compare the exact figure with the table. Don't round it first.

## 4. Credits

| Availability in the month | Credit, as a share of the base fee |
|---|---|
| 99.9% or more | none |
| 99.5% or more, but below 99.9% | 10% |
| 99.0% or more, but below 99.5% | 25% |
| Below 99.0% | 50% |

The base fee is what we invoiced for the subscription in that month: the line of the type "base", reduced by any line of
the type "discount" for the same subscription (invoices show discounts as negative amounts). Usage and support lines are
not part of it. The fee in the contract doesn't matter here, and a part month has the part fee that was invoiced.

Round the credit to the cent at the end, with half a cent going up.

## 5. Plans

- **Standard** and **Enterprise**: credits are given without a claim. If a customer on these plans claims one anyway, the
  claim changes nothing.
- **Flex**: a credit is given only if the customer claimed it. The claim must be for the right service, region and month,
  and we must have received it no later than the 30th day after the end of the month. That is 30 November for October, 30
  December for November and 30 January for December. One claim covers all the downtime of that subscription in that month.

## 6. An example

A customer on the Standard plan pays a base fee of EUR 500.00 for Object Storage, with a discount of EUR 50.00. In June
the service was out from 08:00 to 09:30 on one day, and a planned window for it ran from 08:00 to 09:00. The downtime is 30
minutes of 43,200, the availability is 99.93%, and there is no credit. Had the window been announced too late, the
downtime would be 90 minutes, the availability 99.79% and the credit 10% of EUR 450.00, which is EUR 45.00.
