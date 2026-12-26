# Payments

We have two providers. **Monteveil** takes everything by default. **Cardanell** is the second one, for the cases
below. It costs us more, and it doesn't confirm a sale at once: it sends a file at night with what it has collected.

## Three ways to take money

| Method of `PaymentService` | Used for | What it does |
| :-- | :-- | :-- |
| `sale` | orders, courses | Takes the money in one step. |
| `two_step` | gift cards | Reserves the amount on the card, then collects it. |
| `charge_mandate` | memberships | Takes the money by the direct debit mandate that the member signed. |

Each of them opens a row in `payments` before it asks a provider for anything, and closes it with what came of it.
Money goes back by hand, on the providers' own pages.

## When a provider doesn't answer

Trying again is a matter of `lido/payments/retry.py`, and of the policy for the purpose, in `payments.policies` of the
settings. A purpose without an entry of its own, or without one of the numbers, takes them from `default`.

What we may try again depends on what the provider promises. Monteveil takes an `Idempotency-Key` for sales and
reservations: if it gets the same key twice, it does the work once and gives the same answer. It has no such thing for
mandates.

The second provider is for sales and reservations, where the policy has `fallback`, and only as long as nobody pays
twice. A reservation takes no money, and it lapses by itself after some days. A sale does take money, so before we ask
Cardanell we must be sure that Monteveil hasn't got our request.

If we can't find out whether money was taken, the payment is `unsettled`. A job finds out later, and the customer must
not be told that it failed, nor that it worked.

## Setting the numbers

`payments.timeouts.connect` is how long we wait for a connection, `payments.timeouts.read` how long for the answer
after that. `payments.timeouts.operations` can give one operation a read time of its own. All of them are in seconds,
as are `pause` and `budget` in a policy. The budget is the time after which no new try starts. It ends no try that is
under way.
