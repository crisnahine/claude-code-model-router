# Nightly orders

Every night the program looks at what each bakery needs and orders it. This is how, agreed between purchasing and the
head bakers in November 2026. The run has a report, which goes to purchasing by mail.

## 1. What is needed

For each bakery and each item, in kilos:

1. **Days.** An order arrives on the first day on which the supplier delivers and that is at least `leadDays` after the
   day of the run. It has to last until the delivery after that. Vans come after the baking, so the day of that second
   delivery is covered as well: the days are those from the day of the run to the day of the second delivery, both
   included.
2. **Usage.** For each of these days, we expect the mean of what was used on the last four such weekdays before the day
   of the run. If there is no record for one of the four, the mean is that of the others. Without any record it's 0. On
   Sundays nobody bakes.
3. **Safety.** The `safetyKg` of the item come on top. Weirside keeps twice as much, because its road is closed when the
   river is high.
4. **What we have.** The stock comes off, and so does what is still to come from orders that aren't delivered or
   cancelled: the kilos of the line less those that have arrived. Orders that wait for approval count too, or we would
   order the same again every night.
5. **Packs.** What is missing is rounded up to whole packs. If nothing is missing, nothing is ordered.

## 2. The orders

1. A bakery gets one order for each supplier, with a line for each item that is needed. The price is that of the tier
   for the kilos of the line, and the value of the order is that of all lines.
2. An order that is worth less than `minOrderCents` isn't made. The report names it, and the next night looks afresh.
3. An order that is worth more than `approvalCents` is `waiting`. All others are `approved` at once.
4. A mistake in the data of a supplier or of its items ends the run for that supplier alone. The report names the
   supplier with the reason. Orders that were made for it before that stay, and the other suppliers get theirs.

## 3. Sending

1. After that, the run sends every order that is `approved`, also those that purchasing has approved since the last run.
2. An order is `sent` when the mail server has accepted it. If the server refuses it, the order stays `approved`, the
   report names it with the reason, and the next run tries again.
3. They go one after the other. The mail server takes one connection from us at a time.
4. If the program is stopped between the mail and the record of it, the supplier gets the order a second time, with the
   same number. That does no harm.
5. An order keeps the delivery day that it was made with, however long it waits. The suppliers know what to do with one
   that comes late ([suppliers.md](suppliers.md)).

## 4. Orders by hand

Bakeries can still order by hand, one item at a time. Somebody has thought about such an order, so it goes out at once,
whatever it is worth, and neither the minimum nor whole packs are looked at. If the mail server refuses it, the caller
gets the error, and the order goes out with the next run.
