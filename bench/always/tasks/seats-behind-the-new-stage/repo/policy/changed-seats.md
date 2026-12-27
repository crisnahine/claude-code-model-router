# When the stage changes after seats were sold

People choose a seat for what they can see from it. When we change the stage after that, we owe them something. This page
says what. The words and the numbers of a stage plan are explained in `stage/reading-a-plan.md`.

## 1. The stage of a performance

A performance is played on the version with the highest number of all that were approved and are meant for it.

## 2. What a seat is like

2.1 A seat is **lost** when the plan has it under `seats_out`. It is also lost when it is too close to the forestage: its x
is between `x_from` and `x_to`, both included, and it is less than 150 cm from the edge of the forestage, measured
straight along y.

2.2 A mark is **hidden** from a seat when the straight line between the two, seen from above, crosses a wall that is high
enough. In the stalls that is a wall of 110 cm or more. The circle looks over more: there it takes 270 cm or more. One
such wall is enough.

2.3 Add up the minutes of all marks that are hidden from the seat. Up to 12 minutes the view is **full**. With more than 12 and up to
45 minutes it is **restricted**. With more than 45 minutes we can't sell the seat, and it counts as lost.

## 3. Who is worse off

3.1 A ticket is worse off when its seat is lost, or when it was sold as `full` and the view is restricted now.

3.2 Whoever has already accepted a refund for a ticket, in answer to one of our letters, has it as if it had been sold as
`restricted`. An offer that was declined or not answered changes nothing.

3.3 What counts is the tickets as they are after the last change in `sales/changes.csv`.

## 4. What we do

Take all tickets that a booking has for one performance. Other performances of the same booking are looked at on their own.
The first of these that fits is what we do:

4.1 None of the tickets is worse off: **nothing**.

4.2 The booking has ten tickets or more for the performance, or `yes` under `access` in `people/bookings.csv`: **call**. We ring
them before we do anything else. The list for the call has the seats that are worse off. There is no refund until we have
talked.

4.3 One ticket or more has lost its seat: **move**. All tickets of the booking for that performance get new seats, also those
that aren't worse off, so that nobody is parted from their company. The new seats are as good as the old ones, so there is no
refund.

4.4 The rest: **refund**, for the tickets that are worse off. For each it is the price of a full view less the price of a
restricted view, from the price list, for the day price of the performance, the band of the seat and the type of the ticket.
It is never more than what was paid for the ticket. For guest tickets nothing was paid. When the refund of a booking comes to nothing at all,
we do **nothing**.
