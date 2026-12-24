# Basis point tax, hourly figures, refunds and reminders

This change moves tax to basis points, adds hourly usage figures, a cheaper way to raise a plan's price, refunds and
reminders, and tidies the locking of quota resets. It also counts the days of a cycle without a loop, keeps the quotes of
the other plans when one plan's price is set, and stores the time of an event in whole seconds. What it must do:

- Tax is charged on the net amount, after the discount, at the rate of the region: 19% in DE, 20% in FR and none in
  the US. The discount is a percent that depends on the plan.
- Recording usage and resetting a quota can run on different threads at the same time without blocking each other
  for good.
- A ledger entry has a sequence number. The entries are kept in order of sequence number, and the balance at a
  sequence number counts every entry up to it.
- Usage is summed per hour of the time of the event.
- A charge that is tried again after a timeout is charged once.
- A change to a plan's price shows in the next quote for that plan.
- A part of a cycle is priced by the number of days of the billing cycle it is in.
- A viewer may ask for a refund. Only finance may issue one.
- An invoice is marked as reminded only when the mail was accepted.
- The credit of an invoice is the amount of prepaid credit it used, and the amount due is what is left after it.
