# The quota book

A `QuotaBook` in `quotabook/book.py` knows for one year what each vessel may land of each stock, what it has landed and what was
swapped. This page says what it does.

Weights are whole kilograms, and days are `datetime.date`. The errors `OverQuota`, `NoQuota`, `StockClosed` and `SwapsOver` are in
`quotabook/errors.py`. **Whatever is refused with an error changes nothing in the book.**

Three things are open, and nobody should count on them: the words of an error, which error is raised when there is more than one
reason, and what the number of an entry looks like. Each entry has a number of its own, and that is all.

## Making one

    book = QuotaBook(2026, {("DM-12", "cod"): 20000, ("DM-12", "ling"): 0, ("DM-7", "cod"): 8000})

It gets the year and the quotas for its start. The book makes its own copy, so that nobody changes it by changing the dict later.
A vessel has quota for a stock when the pair is there, even if it's 0 kg.

## Live weight

Quotas are about the fish as it swims. What is landed gutted or headed is counted with more than the scale shows: its weight
times the factor in `FACTORS` in `quotabook/stocks.py`, which depends on the stock and the form. A part of a kilogram counts as a whole
one, so 101 kg of gutted cod at 1.17 are 118.17 kg and count as 119.

## Landings

`book.land(day, vessel, stock, kg, form="whole")` enters a landing and returns the number of its entry. `kg` is what the scale
shows. Slips come in late, so days can come in any order.

**With quota.** The live weight is taken off what the vessel has left. A vessel can go over its quota by up to 5%. That is 5% of its
quota with all the swaps that are in the book, and a part of a kilogram is dropped: 5% of 990 kg are 49 kg. All landings in the
book count, also those of later days. A landing that would go further raises `OverQuota`.

**Without quota.** What gets into the net by accident may come ashore as by-catch: up to 50 kg live weight for each vessel, stock and
day, in one landing or in several. A landing that would go further raises `NoQuota`. By-catch isn't taken off
anybody's quota.

**After the closing.** `book.close(stock, day)` closes a stock, and `day` is the last day on which it's landed as usual. On the days after
it every vessel, whether it has quota or not, can land this stock as by-catch alone: up to 50 kg a day again, not taken off anybody's
quota. Here a landing that would go further raises `StockClosed`. What was entered before the closing stays as it is. Other stocks
aren't affected.

`ValueError` is raised for a day outside the year of the book, for a `kg` below 1, and for a stock or a form that isn't in `FACTORS`.

## Corrections

`book.correct(number, kg)` gives an entry another weight, for a slip that somebody misread. The day, the vessel, the stock and the
form stay. The rules for landings are applied anew, as if the landing with the new weight were entered now and the old one had never
been there. If they refuse it, the old one stays in the book.

With 0 kg the entry is taken out of the book. `KeyError` is raised for a number that isn't in the book, or isn't any more. A `kg` below 0
is a `ValueError`.

## Swaps

`book.swap(day, giver, taker, stock, kg)` moves quota from one vessel to another.

- Both need quota for the stock, or `NoQuota` is raised.
- The giver can't give more than it has left by all that is in the book, also of later days. The 5% don't count here.
- What a vessel got in swaps can't be passed on. So in all its swaps of a stock together, a vessel gives away at most the quota that it
  started the year with. A swap that goes beyond one of these two limits raises `OverQuota`.
- 30 November is the last day for swaps. After it, `SwapsOver` is raised.
- After the last day of a stock that was closed, `StockClosed` is raised.
- `ValueError` is raised for a day outside the year, for a `kg` below 1, and when giver and taker are the same vessel.

## What is left

`book.left(vessel, stock)` is the quota with all swaps, less the live weight of all landings that count against it. When the vessel is
over its quota, it's less than 0. For a vessel without quota it is 0.

With a third argument, `book.left(vessel, stock, day)`, it is what was left at the end of that day: landings and swaps of later days
don't count.

## The entries

`book.entries(vessel=None, stock=None)` is a list of the landings, of one vessel, of one stock, of both or all of them. The
earliest day comes first, and landings of one day are in the order in which they were entered. A correction doesn't change
this order. Each is an `Entry(number, day, vessel, stock, kg, form, live, bycatch)`, a named tuple: `live` is the live weight, and
`bycatch` is `True` or `False`. The list belongs to whoever asked: the book doesn't notice what happens to it.

## Next year

`book.carry_over()` says what each vessel takes along into the next year: a dict with every pair that has quota.

- If something is left, that is taken along, but no more than 10% of the quota with all swaps. A part of a kilogram is dropped.
- If a vessel is over its quota, that much is taken off next year, so the value is less than 0.
