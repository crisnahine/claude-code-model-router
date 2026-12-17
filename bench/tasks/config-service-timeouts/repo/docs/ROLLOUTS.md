# Rollouts

`config/rollouts.json` lists the rollouts. A rollout is active on a date when the date is on or after its `start` and before its `end`. Today, for every question about the config, is 2026-12-01. A rollout applies to a service in a cluster when the cluster is in its `clusters` and the name of the service fits one of its `services` (`*` stands for any run of characters). Its `set` gives the values it applies.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

Questions about a page go to the team's queue and not to the person who last edited it. The queue is read every working day by whoever is on duty.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first few cases they handle are looked at by a second person.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

When a page is replaced, the old version moves to the archive folder and says on its first line that it is replaced. Nothing in the archive decides anything.
