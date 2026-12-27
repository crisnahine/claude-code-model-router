# The payment provider

We take payments through Paywick. This is the part of their contract that we use, in our words.

## Refunds

`POST /v2/refunds` with the charge, an amount, the currency and our own `reference`. The answer is one of:

| Answer | Meaning |
| :-- | :-- |
| 202 | Taken. An event says later how it ended. |
| 402 | Declined: the charge can't be refunded, or not by that much. No refund was made, and no event follows. |
| none within 10 seconds | We don't know. Paywick may have taken the refund or not. |

`gateway.PaywickGateway` raises `GatewayDeclined` for the second and `GatewayTimeout` for the third.

Every call carries an `Idempotency-Key`. Paywick makes one refund for each key: a second call with a key it has seen
gets the answer of the first and moves no money. A call with a new key is a new refund, even when all else is the same,
since a shop may well give the same amount back twice. Keys are kept for 72 hours.

Paywick checks a refund against the charge alone. As long as the charge has money left, it is paid out.

## Events

Paywick posts events to `/webhooks/paywick`, signed with our shared secret (`gateway.verify`). The body is

    {"id": "evt_81", "reference": "refund-12", "status": "pending" | "succeeded" | "failed"}

`pending` says that the bank has it. `succeeded` and `failed` are final: Paywick never changes a refund after either.

We answer 200 once we have dealt with the event. Without a 200 it is sent again for three days. Events of one refund
can come more than once and in any order: a `pending` that got stuck on the way may well arrive after the `succeeded`.

## Charges

`POST /v2/charges` takes the payment at checkout. The website's checkout calls it, not this code; we get the charge's
reference with the paid order.
