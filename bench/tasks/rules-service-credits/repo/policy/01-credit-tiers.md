# 1. Credit tiers

The credit for an incident is a percentage of one month's fee. It comes from the number of minutes between the time our monitor detected the incident and the time the service was restored.

| Minutes | Credit |
|---|---|
| less than 15 | 0 |
| 15 to 59 | 5 |
| 60 to 239 | 10 |
| 240 to 719 | 25 |
| 720 or more | 50 |

This is the base credit. Clauses 2 and 3 can change the minutes or the credit that comes from them.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.
