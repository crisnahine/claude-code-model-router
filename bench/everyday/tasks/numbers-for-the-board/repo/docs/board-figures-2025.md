# Board figures, 2025 and the first half of 2026

These definitions held from the first quarter of 2025 to the second quarter of 2026. `board-figures.md` has replaced them.

- Only accounts of the kind `customer` count. A trial isn't a subscription.
- A subscription is active from its first to its last day, whether it is paused or not.
- All amounts take the rate of the last month of the quarter.
- Only the finished figure is rounded: euros to whole euros, percentages and hours to one decimal.

| Key | Definition |
| :-- | :-- |
| `net_revenue_eur` | Net amounts of the invoices issued in the quarter, less those of the credit notes dated in it. Without drafts and void invoices. |
| `mrr_eur` | Seats times price, less the discount, of the subscriptions active at the end of the quarter. A twelfth of it for yearly ones. |
| `new_customers` | Customers whose first subscription ever started in the quarter. |
| `churn_pct` | Percentage of the customers active on the last day of the quarter before who aren't at the end of this one. |
| `first_reply_hours` | Average time from the creation of a ticket to the first reply, over the tickets created in the quarter. Without monitoring, merged tickets and tickets that have no reply. |
| `overdue_eur` | Invoices with VAT that were due before the last day of the quarter and not paid by the end of it, less the credit notes for them up to then. |
