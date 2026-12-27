# Returns

1. Customers can bring goods back within 30 days of the invoice date, with the invoice.
2. Unopened goods are credited at what the customer paid, less a handling fee of 10%. There is no fee when the fault is ours.
3. Opened paint, glue and masks aren't taken back. Neither is timber that was cut for the customer.
4. Goods that come back between day 31 and day 60 are credited at half of what was paid. After day 60 there is no credit.
5. The credit note names the invoice. `counter/returns.py` works out the amount.

A return never changes the discounts on the lines that the customer keeps.
