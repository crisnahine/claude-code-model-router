# Board figures

These definitions hold from the third quarter of 2026 on. The board agreed to them on 24 June 2026.

## For all figures

- A quarter includes its first and its last day. Its end is its last day.
- Only real customers count: accounts whose `kind` in `customers.csv` is `customer`. Leave out the subscriptions,
  invoices, credit notes and tickets of all other accounts, and tickets that belong to no account.
- A trial (plan `trial`) isn't a subscription.
- A subscription is active on a day if it has started, hasn't ended and isn't paused on that day. A customer is active
  on a day if at least one of its subscriptions is.
- We report in euros. `rates.csv` has one rate for each month and currency, and each figure says which month it takes.
- Round the finished figure alone, never the amounts that go into it: euros to whole euros, percentages and hours to one
  decimal.

## The seven figures

**`net_revenue_eur`**: the net amounts of all invoices issued in the quarter, less the net amounts of all credit notes
dated in the quarter, whatever the date of the invoice that they are for. Net is without VAT. Drafts and void invoices
don't count. Each invoice and each credit note takes the rate of the month of its own date.

**`mrr_eur`**: monthly recurring revenue, which is what the subscriptions that are active at the end of the quarter bring
in per month. That is the seats times the price per seat, less the discount, and for a yearly subscription a twelfth of
it. It takes the rate of the last month of the quarter.

**`new_customers`**: the number of customers whose first subscription ever started in the quarter. A customer who left
and comes back isn't new.

**`churn_pct`**: of the customers who were active on the last day of the quarter before, the percentage who aren't
active at the end of this quarter.

**`net_retention_pct`**: the monthly recurring revenue, at the end of this quarter, of the customers who were active on
the last day of the quarter before, as a percentage of the monthly recurring revenue that the same customers had on that
earlier day. Both amounts take the rate of the last month of this quarter, so that currencies don't move the figure.

**`first_reply_hours`**: the median time from the creation of a ticket to our first reply, in hours, over the tickets
created in the quarter. Nights and weekends count like any other time. Leave out tickets from our own monitoring
(channel `monitor`), merged tickets and tickets without a reply.

**`overdue_eur`**: what our customers owed us too late at the end of the quarter, with VAT: every invoice that was due
before the last day of the quarter and wasn't paid by the end of that day, less the credit notes for it that are dated on
that day or before. An invoice that was paid later was still overdue then, so it counts. Drafts and void invoices don't.
All amounts take the rate of the last month of the quarter.
