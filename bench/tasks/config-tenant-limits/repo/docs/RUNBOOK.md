# Runbook

To see what a tenant gets, read the files named in `docs/PRECEDENCE.md` in order. There is no tool that does it for you, and a value a person remembers from last year is not to be trusted.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

When a page is replaced, the old version moves to the archive folder and says on its first line that it is replaced. Nothing in the archive decides anything.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split in two, and the team splits it when it finds one.
