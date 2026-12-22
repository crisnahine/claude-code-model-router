# Environment variables

`APP__<KEY>=<value>` sets a limit for every tenant, the key written in upper case. `APP_TENANT__<TENANT>__<KEY>=<value>` sets it for one tenant only; the tenant name is written in upper case with each dash as an underscore. Variables of other forms are ignored.

A value is read in the unit of its key. For a key that ends in `_s` the value is a whole number with an optional `s`, `m` or `h` after it: seconds, minutes or hours. For a key that ends in `_mb` it is a whole number with an optional `MB` or `GB`, and 1 GB is 1024 MB. A number with no suffix is already in the unit of its key. For any other key the value is a whole number.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

The team keeps a short list of questions that came up more than once. The list is at the end of the folder and is cleared out every quarter.

Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in the page and should be reported.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split in two, and the team splits it when it finds one.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

When a page is replaced, the old version moves to the archive folder and says on its first line that it is replaced. Nothing in the archive decides anything.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

The files in this repository are copies. The place where the data first enters the process is the system of record, and a mistake found in a copy is fixed there first.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first few cases they handle are looked at by a second person.
