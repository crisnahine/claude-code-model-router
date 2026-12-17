# 3. Lodging

A lodging line covers `nights` nights. Each night is paid up to a cap that depends on the tier of the city: 220 dollars for tier A, 170 for tier B and 130 for tier C. The line earns its converted amount, or the cap times the number of nights, whichever is less.

**3.2 Grade.** For an employee of grade 8 or higher each cap is 20 dollars higher.

**3.3 Event rate.** When the line was booked through an event (`event_booking` is true) the cap, after clause 3.2, is one and a half times as high, rounded down to the cent.

**3.4 Ceiling.** Whatever clauses 3.2 and 3.3 give, a night is never paid for more than 300 dollars.

**3.5** A lodging line with no receipt earns nothing.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split in two, and the team splits it when it finds one.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.
