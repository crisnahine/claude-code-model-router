# On-call

Who was on call at Brackenquay, who answered, and what we pay for it. Brackenquay makes software for harbours and ferry
lines. Six teams run what they build, and each has a rota of its own.

| Path | What is in it |
| :-- | :-- |
| `policy/on-call-pay.md` | The rules for on-call pay. `policy/rates.md` has the amounts. |
| `policy/duties.md`, `policy/severity.md` | What we expect of whoever is on call. Nothing about money. |
| `policy/history.md` | How the pay rules came to be what they are. For reading, not for paying. |
| `people/` | Everyone who can be on call, the teams, our offices and their public holidays in 2026. |
| `rota/<team>.csv` | Who holds the primary and the secondary duty, as planned on 20 October. |
| `swaps/<team>.md` | The swap log: every request to change that plan, and what became of it. |
| `pages/<team>.csv` | Every page of the team from 1 November 00:00 to 1 December 12:00, UTC, as exported on 1 December. |
| `handover/` | The notes that the outgoing engineer writes for the next one. |
| `corrections/<month>.csv` | What went wrong in the pay of an earlier month. |
| `paid/<month>.json` | What was paid, by login. |

The files are complete up to 1 December 2026, 12:00 UTC. In a rota `first_day` and `last_day` are on-call days, both
included, and an empty `secondary` means that the team has no secondary duty then. In the pages an empty `acked_by` is a
page that went away before anybody took it.
