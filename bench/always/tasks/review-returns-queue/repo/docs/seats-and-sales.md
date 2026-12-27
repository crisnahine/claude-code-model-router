# Seats and sales

Each performance has its own line for each of its seats, with the price for that evening. Prices differ from seat to seat, also within
a row: the middle costs more than the sides. The rows go from A at the front to S at the back.

## The states of a seat

| State | Meaning |
| :-- | :-- |
| `free` | On public sale. |
| `held` | In somebody's basket until `held_until`. After that anybody can have it, even if the job that tidies up hasn't come by yet. |
| `offered` | Came back, and is kept for somebody in the returns queue. |
| `sold` | Somebody has a ticket for it. |

## Buying

Seats go into the basket first, for ten minutes. Putting them in again starts the ten minutes anew. `buy` then turns the basket into an
order. The payment page has reserved the money by then and gives us its reference. It collects the money when the order is there, and
lets go of it when we refuse. The web shop shows the seats on public sale, but a page can be some minutes old when somebody clicks.
So `hold` looks at the seats again.

## Giving tickets back

A customer can give back some or all tickets of an order until the performance starts. The price goes to the customer's credit, less
2 pounds for each ticket. For a ticket that cost less than that, there is no credit. The seats go to the
[returns queue](returns-queue.md), and on public sale when nobody there wants them.
