# Flags

`config/flags.json` lists the flags. A flag is enabled for a tenant when the tenant's plan is in `enabled_for.plans`, or the tenant is in `enabled_for.tenants`, or the tenant's organization is in `enabled_for.orgs`, and the tenant is not in `except_tenants`, and every flag named in `requires` is itself enabled for the tenant by these same rules.

The profiles of the enabled flags are applied from the lowest `priority` to the highest, so the profile with the highest priority has the last word. A profile sets the keys it holds and leaves the rest alone.

Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an example and its rule differ, the rule wins.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are kept in the order the items were added.

A table on a page is part of its rule, and a note under a table is part of the table. Read the note before applying the table to a case.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to round, and the rounding is done once, at the point the page names.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be reported to the team, with the name of the page.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

Every case has one result. A case that seems to have two results is read again from the start, because one of the two comes from a rule that does not apply to it.

Pages use the names of things as they appear in the files, in the same case. A name written in a different case in a page is a typing mistake, and the name in the files is the right one.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

The pages do not change during a review of cases. When a page has to change in the middle of a review, the review is finished on the old page and the new page is used for the next one.

If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep applying the rule as it is written until the page changes.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Questions about a page go to the team's queue and not to the person who last edited it. The queue is read every working day by whoever is on duty.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing to add to the defaults.

New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first few cases they handle are looked at by a second person.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.
