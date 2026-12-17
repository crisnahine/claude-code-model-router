# 2. Meals

**2.1 Daily cap.** The meal lines of one claim that have the same date, and are not hosted for a client, share a cap per day. It is 90 dollars for a city of tier A, 70 for tier B and 55 for tier C. The lines are paid in the order they are listed until the cap is used. A line that comes after the cap is used earns 0, and the line that crosses the cap earns what is left.

**2.2 Hosted meals.** A meal for a client (`client_hosted` is true) is not part of the daily cap. It earns up to 120 dollars.

**2.3 Exception.** In a city of tier C a hosted meal earns up to 80 dollars.

**2.4 Receipts.** A meal line with no receipt earns what its converted amount, without alcohol, is, when that is 25 dollars or less, and nothing when it is more. Clause 2.1 and 2.2 apply to the line either way.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split in two, and the team splits it when it finds one.

When a page is replaced, the old version moves to the archive folder and says on its first line that it is replaced. Nothing in the archive decides anything.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.
