# Night jobs and reports

The jobs run one after the other from half past midnight on. `today` is the day that has just begun.

- **J1.** `sweep` puts the hold `expired` on every pallet that has expired. It does so too when some of the cartons are reserved (see L7).
- **J2.** `replenish` fills the empty pick places on the floor. It brings down the pallet of the product that has been in the house longest, by the day it came in. This stays so in 3.0: a pick place is empty again after two days, and which pallet an order gets is settled before, by L4.
- **J3.** `tidy` removes empty pallets that no reservation needs any more.
- **J4.** The report `expiring DAYS` lists the pallets with goods on them that expire within so many days, from today up to and including the last of these days. Those on hold are listed too, with the reason. What has expired already isn't.
