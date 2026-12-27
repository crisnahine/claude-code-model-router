# Orders

An order has a customer, a day on which it leaves (`ship_on`) and lines, each with a product and a number of cartons.

- **O1.** An order is reserved as a whole or not at all. When one line can't be filled, none of the others has anything reserved.
- **O2.** We never promise more than there is. The desks, the scanners and the night jobs work at the same time, and what one of them has read may be out of date a moment later. So the statement that reserves cartons on a pallet makes sure itself that they are free, and whoever comes too late gets `TryAgain`.
- **O3.** Cancelling gives back what was reserved and hasn't been picked yet. What has been picked is on the ramp. The drivers bring it back and enter it with `receive` as a pallet of its own, so cancelling doesn't count it.
- **O4.** An order can be sent when all of it has been picked. Its reservations then become lines in `sent`, which we keep for good.
- **O5.** The pick list follows the places in the hall, so that nobody walks a row twice.
- **O6.** The delivery note has one line for each product and lot, with the expiry date, or `no date` where there is none, and the day on which the goods arrive.

What the numbers of a pallet mean: `quantity` is the cartons that are on it, and `reserved` those of them that are promised to an order and haven't been picked. Picking takes cartons off both.
