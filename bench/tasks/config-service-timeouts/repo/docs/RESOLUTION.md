# How the settings of a service in a cluster are resolved

The four settings are `request_timeout_ms`, `connect_timeout_ms`, `max_retries` and `pool_size`. Work out the value for a service running in a cluster in the steps below, from the first to the last. A step that sets a key replaces the value the steps before it gave. `cpu_limit` is a setting like the others, and other settings may refer to it (`docs/TEMPLATES.md`).

1. `defaults` in `config/base.json`.
2. The preset for the tier of the service, `tiers.<tier>` in `config/base.json`; the tier is in the service's file.
3. `config/envs/prod.json`. Every cluster here runs the prod environment.
4. The region of the cluster, `config/regions/<region>.json`.
5. The rules in `config/rules.json` whose `match` fits the name of the service (`*` stands for any run of characters) and whose `only_regions`, when it is not empty, holds the region of the cluster. They are applied from the lowest `priority` to the highest.
6. `settings` in the cluster's file, and then, when the cluster's file has an entry for the service under `services`, that entry.
7. `settings` in the service's file, except the keys listed in the cluster's `pins`: a pinned key keeps the value it had after step 6.
8. The rollouts that are active (`docs/ROLLOUTS.md`), from the lowest `priority` to the highest. A rollout does not change a pinned key either.
9. Computed values (`docs/TEMPLATES.md`).
10. The caps in `config/base.json`: a value above its cap becomes the cap.

Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a case that needs one is set aside and reported to the team.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first few cases they handle are looked at by a second person.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

Questions about a page go to the team's queue and not to the person who last edited it. The queue is read every working day by whoever is on duty.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a number does not.

These pages are kept by the team that owns the process they describe. If a page here and what a person told you differ, the page wins, and the person should be asked to fix the page.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by its number. The numbers are not reused after a step is removed.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not have to check the rest of the page.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the rule that is more specific to the case is applied before the more general one.

The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a stray character in a file is found the day it is added.
