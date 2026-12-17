# Service credit policy

This folder holds the rules for service credits and the cases to which they apply. Read the numbered files in order. A rule in an amendment (folder `amendments/`) replaces the clause it names, from the date the amendment gives, and only for the incidents that date covers. Files under `archive/` are old versions and decide nothing.

A case is decided by working through the clauses in the order of the files: tiers, exclusions, plans and caps, then claims. The result is the credit in percent of one month's fee, as a whole number, or 0 when there is none.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.
