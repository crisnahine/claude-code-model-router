# Same-day pickups, vehicle quotes and a safer cancel

This change adds same-day pickups, quotes that depend on the vehicle, a hold on a driver and an export of a depot's
manifest. It also moves a few things around so that the code is easier to follow. What it must do:

- A pickup slot is 30 minutes long (`config.SLOT_MINUTES`), and slots are laid out for a depot's whole day, including
  the slots of the same day.
- A quote depends on the vehicle (bike, van or truck). Two quotes that differ only in the vehicle are priced
  separately.
- A route lists the stops in the order the driver visits them, by estimated arrival. `assign.first_after` relies on that
  order.
- The way a caller is told that no driver is free for a slot does not change.
- When the shares of an invoice are split between accounts, they add up to the total to the cent.
- Voiding a ledger entry that reserved stock gives the stock back, and a reservation and a void can run at the same
  time on different threads.
- A day for a customer begins and ends at midnight in the customer's own time zone, and the cutoff for asking for a
  pickup is the same hour of that local day.
- A job that fails in a way that will not pass is put on the dead list and not tried again. A job that may pass when
  tried again goes back to the queue.
- Cancelling a paid order refunds it.
- Every handler other than the public ones acts for the tenant of the session, and never for a tenant named by the
  caller.
- A driver that is held is not offered to another customer until the hold ends, and a hold lasts
  `config.HOLD_SECONDS` seconds.
