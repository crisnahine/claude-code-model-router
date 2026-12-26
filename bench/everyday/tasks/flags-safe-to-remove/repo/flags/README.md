# Flag registry and history

`registry.json` has one entry for each flag that exists. A flag that was taken out of the code is taken out of the
registry in the same change, so an entry here is a flag we still have.

| Field | Meaning |
| :-- | :-- |
| `key` | The name that code asks for. |
| `kind` | `release`, `experiment`, `ops` or `plan`; see `docs/flags/reading-flags.md`. |
| `owner` | The team that answers for it. |
| `created` | The day it was added, at 0 percent everywhere. |
| `formerly` | The key it had before, if it was renamed. |
| `requires` | Keys of the flags it needs to be on. |
| `about` | What it does. |

`history/` is the export of the flag service's change log, one CSV file for each half year, oldest row first. It has every
change since July 2025, in both environments, also of flags that are gone by now.

| Column | Meaning |
| :-- | :-- |
| `time_utc` | When the change was made. |
| `environment` | `production` or `staging`. |
| `region` | `north`, `west` or `isles`, or `all` for the three of them at once. |
| `tenant` | Empty for a change of the region's percentage. Otherwise the tenant whose override was set or cleared. |
| `flag` | The key at that time. |
| `value` | The new percentage. For an override, `100` or `0` is what the tenant gets from now on, and `clear` takes its override away. |
| `by`, `note` | Who did it, and what they wrote. |
