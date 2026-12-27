# Invoices

`python3 -m coldbook invoice C014 2026-11`. An invoice is the customer's line in the month report with VAT and a date on
it, so its sums are those of the report by definition. A customer whose charges go on a payer's line gets no invoice.

- The number is the month and the customer: `202611-C014`.
- VAT is 20% of the net amount for lines in pounds, rounded to a penny. For euros and kroner there is none: the customer
  accounts for it at home.
- It is due 30 days after the last day of the month.
- A section without charges isn't shown. Credits are shown as one negative amount.

An invoice that went out is never changed. If the office finds a mistake later, the customer gets a credit in the month
in which we found it (`credits`, kind `sum`), with the number of the invoice as the reason.
