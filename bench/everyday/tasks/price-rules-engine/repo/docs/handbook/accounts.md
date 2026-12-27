# Customer accounts

- A new account starts without a tier, with 14 days to pay and a limit of £500.
- The pricing group reviews tiers in January and July. R. Tamsin enters changes in `data/customers.csv`; nobody else does.
- The statement run on the first of the month puts each open invoice in a column by how late it is: not yet due, up to 30
  days, up to 60 days, and older. `counter/statements.py` does this.
- An account with anything in the last column is on stop. Orders are still quoted, but not released to the warehouse.
- The credit limit is looked at when an order is released, not when it is quoted.
