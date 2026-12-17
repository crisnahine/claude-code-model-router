# 1. Currency

All limits are in US dollars. A line in another currency is converted to US cents first, at the rate in `rates.csv` for the month of the date of the line: the amount in the smallest unit times the rate, rounded to the nearest cent, with a half going up. A line in US dollars is not converted.

For a meal, the alcohol on the line (`alcohol_minor`) is taken out of the amount before the rest is converted. Alcohol is never paid.

A limit is applied after the conversion. A mileage line has no amount and is not converted.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first few cases they handle are looked at by a second person.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

When a page is replaced, the old version moves to the archive folder and says on its first line that it is replaced. Nothing in the archive decides anything.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.
