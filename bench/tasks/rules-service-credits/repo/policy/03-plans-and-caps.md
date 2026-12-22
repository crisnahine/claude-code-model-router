# 3. Plans and caps

The base credit is changed by the customer's plan, and the result is limited by a cap. The multiplier is applied to the credit in percent and the result is rounded down to a whole number before the cap is applied.

| Plan | Multiplier | Cap |
|---|---|---|
| Standard | 1 | 25 |
| Business | 1.5 | 40 |
| Enterprise | 2 | 60 |

**3.2 Free plan.** A Free plan earns a credit only when the incident hit the whole region (`region_wide` in the case file). The credit is then half of the Standard credit for the same minutes, rounded down, and the Standard cap applies. When the incident hit only part of the region, the Free plan earns nothing.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.
