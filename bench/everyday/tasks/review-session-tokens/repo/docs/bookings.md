# Bookings

A booking is for one room, from one time to another on the same day.

- It starts and ends on a quarter of an hour, and lasts from 15 minutes to 8 hours.
- It lies within the hours of the house: 07:00 to 21:00 on weekdays and 09:00 to 17:00 on Saturdays. The houses are
  closed on Sundays and on the days in `opening_hours.CLOSED`.
- Two bookings of a room don't overlap. One may start at the minute at which another ends.
- It is made at most 60 days ahead and never for a time that is over.
- A member may hold 5 bookings to come. A manager may hold any number.

A member cancels their own bookings, a manager anybody's. Up to 2 hours before the start it is free. After that the
booking still counts for the month as if it had taken place. Once it has begun it can't be cancelled.

## What it costs

Every plan has a number of credits a month in it (`allowances.PLANS`). A booking uses a room's credits for each hour: a
phone booth half a credit, the board room three. Shorter times use their part of that, down to the quarter hour. What
goes beyond the plan is on the invoice of the month in which the booking starts, at the plan's price for a credit, and
part of a krona counts as a whole one.
