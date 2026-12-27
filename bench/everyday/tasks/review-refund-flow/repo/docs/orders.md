# Orders

| Status | Meaning |
| :-- | :-- |
| `new` | Placed, not paid yet |
| `paid` | Paid, waiting in the warehouse |
| `cancel_requested` | The customer cancelled it before dispatch. The nightly job takes it from here |
| `cancelled` | Cancelled before dispatch |
| `dispatched` | Handed to the carrier |
| `delivered` | The carrier says that it arrived |
| `refunded` | Every unit was refunded |

Stock is taken when an order is paid, not when it leaves the warehouse. A customer can cancel an order that is `paid`.
After dispatch it is a return, and starts with a refund request once the parcel has arrived.

## The nightly cancellation

`shop/jobs/cancellations.py` goes through the orders in `cancel_requested`. It marks each as `cancelled` and asks for a
refund of the whole order in the shop's own name. It works through them oldest first.

## Prices

An order line keeps its price as it was when the order was placed. A discount code is spread over the lines by their
share of the order, in whole cents, and the cents left over go to the first lines, one each. What a line comes to
after that is its `paid`. It is a total for the line and need not divide evenly by the number of units.
