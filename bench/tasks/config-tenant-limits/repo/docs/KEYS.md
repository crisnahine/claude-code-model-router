# The five limits

`rate_limit_rps` is requests a second. `upload_max_mb` is the largest upload in MB. `session_timeout_s` is the idle time before a session ends, in seconds. `retention_days` is how long data is kept. `webhook_retries` is how many times a failed webhook is sent again.

All five are whole numbers. In the JSON files they are in the unit their names end in.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

When a page is replaced, the old version moves to the archive folder and says on its first line that it is replaced. Nothing in the archive decides anything.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

Questions about a page go to the team's queue and not to the person who last edited it. The queue is read every working day by whoever is on duty.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first few cases they handle are looked at by a second person.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.
