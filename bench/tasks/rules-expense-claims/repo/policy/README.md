# Expense policy

This folder holds the expense rules and the claims they apply to. Read the numbered files in order. A rule in an amendment (folder `amendments/`) replaces the clause it names, from the date the amendment gives, and only for the lines that date covers. Files under `archive/` are old versions and decide nothing.

The result for a claim is the amount finance approves, in US cents, as a whole number: the sum of what each of its lines is approved for. A line is approved for zero or more. Work through each line with clauses 1 to 8, in that order. Lines of a claim are taken in the order they appear in the claim file.

Employees are in `employees.json`, leave is in `leave.json` and the exchange rates are in `rates.csv`. The cities and their tiers are in `annex-cities.md`.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split in two, and the team splits it when it finds one.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.
