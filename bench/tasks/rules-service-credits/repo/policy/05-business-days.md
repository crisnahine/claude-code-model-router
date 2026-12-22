# 5. Business days

**5.1** A business day is a Monday to Friday that is not a holiday of the region of the service. The holidays of each region are in the files of `holidays/`. A holiday that falls on a Saturday or a Sunday is not moved to another day.

**5.2 Counting.** To count business days after a day A up to a day B, count the business days that are later than A and no later than B. A itself is not counted, and B is counted when it is a business day. Example for the region us: after Friday 2026-02-13 up to Tuesday 2026-02-17 the business days are Tuesday only, because Monday 2026-02-16 is a holiday, so the count is 1.

**5.3** The region is the region of the service in the case file, whatever the region of the customer's office.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.
