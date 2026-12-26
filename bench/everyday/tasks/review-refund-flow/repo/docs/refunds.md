# Refunds

This is how refunds work from release 4.12 on. Before it, a refund always gave back a whole order, at most once.

## 1. What can be refunded

1.1. A refund lists items: lines of one order, each with a number of units. A request with no list takes every unit
of the order that is still left.

1.2. A unit is refunded once. It is taken from the moment a refund with it is asked for. If that refund is rejected or
fails, its units are free again. A request for more units than are left is refused as a whole.

1.3. The order must be paid, and either delivered or cancelled before dispatch. After delivery the customer has 30 days
to ask. `policy.py` checks this, on the day of the request.

## 2. How much

2.1. A line's `paid` is what the customer paid for all its units together, after discounts, tax included. A refund of
some of the units gives back their part of it. Once all units of a line have been refunded, in one refund or in
several, the customer has back exactly what the line cost: not a cent less and not a cent more.

2.2. The shipping charge goes back once, with the refund that takes the last units of the order. If that refund is
rejected or fails, the charge is free again, like the units.

2.3. A refund that would come to nothing is refused.

## 3. Approval

3.1. Refunds up to a limit go straight to the payment provider. The limit is for the order, so that a large refund
can't be cut into small ones: when a new refund and the order's other refunds that weren't rejected and didn't fail
come to more than the limit together, the new one waits for approval. `config.APPROVAL_LIMIT` has the limit for each
currency. This holds for whoever asks, the nightly jobs included.

3.2. A supervisor approves or rejects it, but never one that they asked for themselves. Anybody else gets a 403.

3.3. An approved refund goes to the provider at once. One that was decided can't be decided again.

## 4. Sending it

4.1. `docs/payment-provider.md` says how the provider wants to be called. When it doesn't answer in time we ask again,
three times in all. After the third time the refund stays `processing`: either an event settles it, or it turns up in
the report on stuck refunds, and somebody looks.

4.2. When the provider declines a refund, it has failed.

## 5. Settling it

5.1. The provider's events say how a refund ended. A refund is settled once, when it succeeds:

- the ledger gets its entries, with the shipping charge on an account of its own (`docs/ledger.md`),
- units of an order that was never dispatched go back into stock. What a customer sends back is booked in by the
  warehouse, not here,
- the customer gets a mail with the amount,
- the order becomes `refunded` when every unit of it is in a refund that succeeded, and keeps its status otherwise.

5.2. When a refund fails, staff get a mail. The customer doesn't.

## 6. Who sees what

6.1. Customers can ask for refunds of their own orders, and see the refunds of their own orders. Staff can do both for
every order.

6.2. For an order or a refund of somebody else, a customer gets the same 404 as for one that doesn't exist.

6.3. The API shows a customer the state, the items and the amounts of a refund. Who asked for it and who decided is for
staff only.

## 7. The daily report

For each currency: how many refunds succeeded on that day, what they came to for goods and for shipping, and how many
refunds wait for approval at the time the report is made.
