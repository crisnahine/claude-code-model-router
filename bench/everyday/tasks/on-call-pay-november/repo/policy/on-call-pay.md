# On-call pay

In force since 1 July 2026. People operations works the amounts out once a month, from the files in this repository.

## 1. Words

1.1 An **on-call day** is the 24 hours from 09:00 to 09:00 on the next day, on the clock of the team's office. It carries
the date on which it starts.

1.2 The pay of a month is about the on-call days that carry a date of that month. The night after the last of them, up to
09:00 on the first of the next month, is still a part of it. The night before the first of them is not.

1.3 A team has a **primary duty** and mostly a **secondary duty**. Who holds them is in the rota, as changed by the swaps
of section 2. Someone who is only a `shadow` in the rota holds no duty.

1.4 A team's clock is that of its office (`people/teams.csv`). An engineer's **own clock** is that of the office in
`people/people.csv`, also when the engineer is on call for a team of another office. `people/offices.csv` has the time of
each office.

## 2. Swaps

2.1 Only an entry of the swap log that was approved changes who holds a duty. A request that is open, declined or
withdrawn changes nothing. Neither does an arrangement that people made among themselves, even if a handover note
mentions it.

2.2 The approval has to come before the on-call day starts. When an entry is about several on-call days and the approval
came after the first of them had started, the entry counts for the on-call days that started after the approval. For the
others the duty stays where it was. Part of an on-call day is treated in the same way: what counts is when the on-call
day started, not when the part starts.

2.3 The entries of a log apply in the order of their numbers. Each takes the duty as the entries before it have left it.

2.4 Whoever takes a duty over holds it, with the pay that belongs to it. The one who gave it away holds nothing for that
time. Times in the swap log are on the team's clock.

## 3. Standby pay

3.1 Whoever holds a duty gets the standby rate for each on-call day, whether a page came in or not. The rate depends on
the duty and on the kind of day, and the date that the on-call day carries decides that for all of its 24 hours:

- **public holiday**, when that date is a public holiday at the office of the engineer who holds the duty, on whatever day
  of the week;
- **weekend**, when it is any other Saturday or Sunday;
- **weekday**, for the rest.

3.2 When two people each hold a duty for a part of the same on-call day, each gets the part of the engineer's own rate
that matches the hours: 6 of the 24 hours give a quarter of it.

3.3 Someone who holds duties in two teams on the same day gets the standby pay of both.

## 4. Callout pay

4.1 A page **counts** when all of this is true:

- its kind is `alert` or `manual`, not `test`;
- the engineer who acknowledged it held the primary or the secondary duty of the page's team at that moment;
- the engineer acknowledged it outside office hours. Office hours are Monday to Friday from 09:00 up to 17:30 on the
  engineer's own clock, but not on a public holiday of the engineer's own office.

The moment of the acknowledgement decides, not when the page was raised or resolved.

4.2 A **callout** starts when an engineer acknowledges a page that counts. It lasts until that page is resolved, but one
hour at least.

4.3 When the same engineer acknowledges another page that counts before the callout is over, that page belongs to the
callout, whichever team it is from. The callout then lasts until the last of its pages is resolved, if that is later. The
hour of 4.2 is part of the callout: a page 40 minutes after the first belongs to it even if the first took ten minutes.

4.4 A callout is over four hours after its start, even if a page is still open. The next page that counts starts a new one.

4.5 A page that doesn't count never starts a callout and never makes one longer.

4.6 A callout is paid by the hour, from its start to its end, rounded up to a full quarter of an hour. The night rate is
paid for the whole callout when it starts from 22:00 up to 06:00 on the engineer's own clock, and the day rate when it
starts at any other time.

4.7 A callout belongs to the on-call day in which it starts, that of the team whose page started it.

## 5. Who gets what

5.1 The rates are those in force on the date that the on-call day carries, for standby and for callouts.

5.2 The contract in `people/people.csv` holds for the whole month:

| Contract | Standby pay | Callout pay |
| :-- | :-- | :-- |
| `standard` | Yes | Yes |
| `all-in` | No, the salary covers it | Yes |
| `contractor` | No | No. Contractors put their hours on their own invoices |

5.3 The contract changes only who is paid, not who holds the duty.

## 6. Corrections

The file in `corrections/` with the name of the month that is being paid lists what went wrong in an earlier month. Its
`approved` amounts are added to the pay, and a negative one is taken off. The others wait or were turned down. The files
of other months were settled in those months.

## 7. The amount

What somebody is owed for a month is the standby pay, the callout pay and the approved corrections together, in euros and
cents. Round nothing on the way.
