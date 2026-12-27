# The month report

`python3 -m coldbook month 2026-11`, or `month.build(store, "2026-11")` in code. The office makes it on the first working
day of the next month, sends the invoices from it, and makes it again whenever a customer asks about an old month.

## 1. Which charges a month has

**Storage.** A lot is pallets of one customer that came together and leave together, and `stays` has a row for each. It is
charged for each night that it is in store, which is each day on which it is still there at midnight. A lot that arrives
on the 3rd and leaves on the 5th has two nights, those of the 3rd and the 4th. One that arrives and leaves on the same
day has none. A month has the nights of its own days, however long ago the lot came. Some have been with us for more than
a year.

Each stay with at least one night in the month is one charge: the rate of each night, added up, times the positions
that the lot takes. The day of the charge is that of its last night in the month.

**Handling.** Each move of the month is one charge: the pallets times the rate for that kind of move. Its day is the day
of the move.

**Jobs.** Each job of the month is one charge: the quantity times what the service costs, but no less than the minimum of
the service. Its day is the day of the job. A service has one price, the one in `services`, whatever the day.

Each charge is a whole number of pence.

## 2. Which rate holds

A rate holds from its `from` day until the day before the next rate of the same kind and code for the same customer.
Rates can change on any day of a month, and every night and every move has the rate of its own day.

A customer who has agreed a rate with us pays that. Where none of the customer's own rates holds on a day, the standard
rate of that day does (`customer` is `*` there). A customer's own rate without pence ends the agreement: from that day
on, the standard rate holds again, until a later agreement.

## 3. Whose line a charge goes on

A charge goes on the line of the customer's `payer`, or on the customer's own line where there is no payer. That is one
step: a payer's own payer plays no part.

A customer can ask us to remove their row. The charges stay, and so do the rates that we agreed. Such a customer, or such
a payer, has a line with the ID, the name `(removed)` and pounds. Nobody else's line changes by that.

## 4. Currency

A line is in the currency of the customer that it is for. Pounds stay as they are. For euros and kroner, each charge is
converted by itself, at the exchange rate of the day of the charge, and rounded to a whole cent or øre, a half going up.
Then the charges are added. The bank gives no rate on days when it is closed. The rate of such a day is that of the last
day before it with a rate, be it in the month before.

## 5. Credits

A credit belongs to the month in its `month` column, and goes on the line of its customer's payer in the same way as a
charge. There are two kinds:

- `sum`: an `amount` in the currency of the line.
- `share`: a `percent` of one charge of that customer, the move or the job that `of` names. It is that part of the charge
  as we converted and rounded it for the line, rounded once more in the same way. The charge can be from the same month or
  from any month before. In the second case it is worth what it was then: the rate and the exchange rate are those of its
  own day.

A customer who has a credit and no charge in the month has a line as well.

## 6. What the report holds

    {"month": "2026-11",
     "customers": [{"customer": "C014", "name": "...", "currency": "EUR",
                    "storage": 0, "handling": 0, "jobs": 0, "credits": 0, "total": 0}, ...],
     "sites": [{"site": "HAR", "storage": 0, "handling": 0, "jobs": 0, "total": 0}, ...]}

One line for each customer with a charge or a credit on it, in the order of the IDs, amounts in cents, øre or pence.
`credits` is what we give back, as a positive number, and `total` is the three sections minus the credits. It can be
below zero.

One line for each site with a charge, in the order of the codes. Sites are in pence, before any conversion, and credits
play no part there.

## 7. The store as it is now

The office keeps `coldbook serve` open all day and corrects rows while it goes through the report. So a report shows the
store as it is at the moment when it is asked for. A row that was corrected or removed a minute ago counts, whether or not
the same process has made a report before.

## 8. How long it may take

The line to the table service is slow, and nearly all the time goes into waiting for it. So we count calls to the store,
not seconds. The report of the current month, or of the month before it, makes 60 calls at the most. That holds up to twice
the size of our biggest month so far: 5,000 moves, 3,000 stays, 2,000 jobs, 200 credits and 150 customers. The years of
rows that the store has from before play no part in it. An older month may take longer.
