# How a setting is resolved

The five limits are `rate_limit_rps`, `upload_max_mb`, `session_timeout_s`, `retention_days` and `webhook_retries`. The value a tenant gets for a limit is worked out in the steps below, in this order. A step that sets a limit replaces the value of the step before it.

1. `config/defaults.json`.
2. The file of the environment the servers run in, `config/env/<DEPLOY_ENV>.json`. `DEPLOY_ENV` is set in `deploy/<DEPLOY_ENV>.env`.
3. The settings of the tenant's organization, `config/orgs/<org>.json`.
4. The preset of the tenant's plan, `config/plans/<plan>.json`.
5. The settings of the tenant, `config/tenants/<tenant>.json`.
6. The profiles of the flags that are enabled for the tenant (`docs/FLAGS.md`).
7. The environment variables of `deploy/<DEPLOY_ENV>.env` (`docs/ENV.md`).
8. The limits of `config/limits.json`, which are applied last.

**Locks.** An organization's file may list keys under `locked`. Steps 4 and 5 do not change a locked key: its value stays what it was after step 3. A flag profile (step 6) does not change a locked key either, unless the flag says `override_locks`. A global environment variable (step 7, `APP__...`) does not change a locked key. An environment variable that names one tenant (`APP_TENANT__...`) does, and so does the limit step.

**Limits.** For each key, `limits.json` gives a `min` and a `max`. A value below the `min` becomes the `min`, and a value above the `max` becomes the `max`. When the key also lists a `plan_max` for the tenant's plan, that number is the `max` for the tenant and the general `max` is not used.

Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and the parts are given one after the other.

A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not reopened unless the lead says so, and the page is fixed for the cases that come next.

Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that read these files, and the tools do not care about case in names of files.

Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not changed once other pages link to it.

The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still holds, is kept with a new review date.

Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock of the place the file is about.

A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a second set of rules.

Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, with two digits for the month and the day.

The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon as the page here changes, and the saved copy should be thrown away.

Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they need changing in one place only.

The people who use these pages are not always the people who wrote them. A page should make sense to someone who has not seen the earlier ones, and short pages are better than clever ones.

The files are checked into version control. The history of a file shows who changed it and when, and a change that has to be undone is undone by a new change and not by editing the history.

If you find two pages that disagree and neither says it replaces the other, treat the one with the later date at its top as the newer, and report the clash.

Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing unless the page says otherwise.

A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so when it does.

Work through the cases one at a time and write each result down before going on to the next. A result that is worked out in your head is the likeliest to be wrong.

This folder is read by people and by programs. A program reads only the files it was told to read, and a person may read more. The result a person works out should match what a program would give.
