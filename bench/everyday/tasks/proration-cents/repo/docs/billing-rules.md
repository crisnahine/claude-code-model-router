# Billing rules

These rules are section 6 of our terms, in the words we use ourselves. The auditors check invoices against them. Where
the code or an old invoice does something else, that is an error.

## 1. Days

1.1 We sell whole days. A day runs from midnight to midnight on the clocks at the customer's place, that is, in the time
zone of the account, with summer time where and while it applies there.

1.2 The journal keeps the moment of each entry in UTC. The day of an entry is the day it was in the account's time zone
at that moment.

## 2. Periods

2.1 An account is billed per month or per year. The first period starts on the day of the account's `start` entry, the
anchor.

2.2 Per month: each later period starts on the anchor's day number, and in a month without that day on the month's last
day. We always count from the anchor, so an account that began on 31 January has periods from 28 February, 31 March and
30 April.

2.3 Per year: each later period starts on the anniversary of the anchor. For an anchor on 29 February that is
28 February in a year without a 29th.

2.4 A period ends on the day before the next one starts. Its length is the number of its days, first and last included.
Months and years aren't equally long, and neither are periods.

## 3. From when an entry counts

3.1 A change of the plan or of the seats counts for the whole of its day, whatever the hour: that day is billed by the
new plan and no longer by the old one.

3.2 If there are several changes on a day, only what stands at the end of the day counts. A day that ends with the plan
and seats that it began with has no change.

3.3 A cancellation counts from the day after its own. The customer keeps the desk until midnight, and pays for that day.

3.4 A plan can have a minimum number of seats. An account with fewer is billed for the minimum. Wherever these rules or
an invoice speak of seats, they mean the seats that we bill.

3.5 A coupon takes a percentage off the plan. What counts for a period is the coupon that stands at the end of the
period's first day, and it counts for the whole period. A new `coupon` entry takes the place of the one before, and
`coupon_end` ends it.

3.6 An add-on is billed for whole periods: it's on the invoice of each period at the end of whose first day the account
has it. We neither credit nor charge anything for an add-on that comes or goes later in a period.

## 4. What is on an invoice

4.1 The invoice of a period is drawn up when the period's first day is over. It bills the whole period in advance: one
line for the plan and the seats that stand at the end of that first day, then one line for each add-on, in alphabetical
order of their codes. So a change on the first day of a period is in that invoice already and brings no adjustment.

4.2 Before these lines come the adjustments for the period before, one after the other in order of days. For each day
after that period's first day from which a change or a cancellation counts, there is

- a credit for the plan and the seats that stood before, and
- a charge for the plan and the seats that stand from then on,

both from that day to the last day of that period. For a cancellation there is only the credit.

4.3 After a cancellation, one more invoice can follow, with adjustments and nothing else. A period for which the rules
give no line has no invoice.

## 5. Amounts

5.1 The price list has a price per seat and period for each plan, and a price per period for each add-on. The coupon
takes nothing off an add-on.

5.2 The amount of a line for a plan is

    price x seats x (100 - coupon) / 100 x days billed / length of the period

For an adjustment, the coupon, the days and the length are those of the period that is adjusted.

5.3 The amount of a line is worked out exactly and rounded to a whole cent once, at the very end. Nothing on the way to
it is rounded, be it the price of a day, of a seat or after the coupon.

5.4 We round to the nearest cent, and half a cent away from zero: 12.5 cents become 13, and -12.5 cents become -13. So a
credit and a charge for the same thing always cancel out.

5.5 Tax is due on each tax class: the amounts of all lines of the class are added up, credits included, and the class's
rate is taken of that sum. The result is rounded once, by rule 5.4. Every class that has a line on the invoice is shown,
even at a rate of 0.

5.6 The total is the sum of all lines and taxes. It can be below zero. We then pay it out or set it off.

5.7 The preview on the "Change plan" page shows the same days and amounts as the invoice that follows.
