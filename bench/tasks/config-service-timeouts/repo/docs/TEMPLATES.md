# Computed values

A value written as a string that begins with `=` is computed, once all the steps up to 8 have been applied, from the final values of other settings. The text after the `=` is an expression of setting names, whole numbers and the operators `+`, `-`, `*` and `//` (division rounded down), with the usual order of operators. A name stands for the final value of that setting. A computed value may use another computed value; work from the ones that use no computed value.

Example: when the final `cpu_limit` is 4 and `pool_size` is `=cpu_limit * 8`, the `pool_size` is 32.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split in two, and the team splits it when it finds one.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.
