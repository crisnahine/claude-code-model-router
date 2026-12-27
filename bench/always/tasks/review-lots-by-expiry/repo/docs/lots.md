# Lots and expiry dates

*Agreed on 9 October 2026 with the quality desk and the food makers. In force from release 3.0.*

A lot is what a maker produced in one go. It's printed on the label of a pallet, most often with an expiry date. Until release 2.x we sent out what had come in first. From 3.0 on we send out what expires first.

- **L1.** Goods that come in get the lot and the expiry date of their label. A label without a date means that the goods don't expire, and the pallet has no expiry date then.
- **L2.** The pallets that are in the house when we go over to 3.0 stay in the stock, all of them, just as they are. Each gets the lot `OLD-` with its number behind, and as its expiry date the day it came in plus the days that `shelf_lives` has for its product. A product without a line in `shelf_lives` (ice, salt, cartons) doesn't expire, so its pallets get no date.
- **L3.** Goods are good through their expiry date, that day included. On the day after, they have expired.
- **L4.** An order gets the pallets that expire first. Pallets without an expiry date come after all that have one. Between equal ones, the lower pallet number goes first.
- **L5.** Each customer wants some days left: `customers.min_days`. They count from the day on which the goods reach the customer to the expiry date, and exactly that many are enough. The goods leave on the order's `ship_on` and are under way for the customer's `days_under_way`. Pallets without an expiry date are always good enough. The office fills in the days once 3.0 runs. Until then they are 0.
- **L6.** The quality desk can put a hold on a pallet. From then on no order gets anything of it, and no night job moves it. By hand it can be moved, to the cage of the quality desk for instance. Lifting a hold comes with 3.1.
- **L7.** A hold leaves alone what was reserved before it. That is still on the pick list and gets picked. When the goods must not go out, the quality desk cancels the order.
- **L8.** A second hold on the same pallet is no error. It changes nothing, and the first reason stays.
- **L9.** When a maker calls a lot back, `trace LOT` has to name every order with goods of that lot: those that have them reserved or picked, and those that they were sent with, however long ago. A cancelled order has none.
