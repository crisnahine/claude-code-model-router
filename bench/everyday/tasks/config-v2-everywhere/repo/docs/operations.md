# Operations

Who runs what, when, and what to do when it stops. For changes to the settings, see [config v1](config-v1.md) and [the move to config v2](config-v2-migration.md).

## When the jobs run

| Job | When | How long | Who minds when it is late |
| :-- | :-- | :-- | :-- |
| `intake` | When a manifest comes in | Under a second | The shop, at once |
| `rates` | When the web shop or the counter asks | Milliseconds | Everyone |
| `sorting` | Before each wave | A second | The hall, within the wave |
| `notices` | Every five minutes | Up to a minute | Customers, from an hour on |
| `tracking` | Every ten minutes | Two to four minutes | The tracing desk |
| `retention` | Once a night | Up to an hour | Nobody, for a few days |
| `billing` | The first working day of the month | Ten minutes | Finance, by noon |

The scheduler starts each job in a process of its own, so one that hangs doesn't hold up the others. It kills a job after two hours.

## When something stops

### A job won't start

Look at the last line of its log. A `ConfigError` names the file or the key. The usual cause is an environment variable that a new host doesn't have. The host's variables come from the vault through `/etc/tarnside/jobs.env`. Ask the platform desk to add one. Don't put a secret into a config file to get going again: the repository is readable by the whole company.

### The shop gets no prices

`rates` raises `UnknownZone` when the web shop sends a zone that we have no factor for. That happens when the shop's list of regions was updated before ours. Add the zone, with the factor from the price sheet, and release. Until then the shop shows "ask us for a price", which is fine for an hour and not for a day.

### Everything ends up in the overflow chute

The hall reports it by phone. Look at the plan of the wave in the log: when each parcel has the same chute, a rule at the top fits everything. When the plan looks right, the belt itself is out of step, and the hall has to reset it.

### Customers get no notices

1. See whether the time is inside the quiet hours. Notices wait for their end, and go out together in the morning.
2. See whether the mail host refuses us. It cuts off a sender who tries too often, for an hour at a time. The log then has `421` in it.
3. See whether the gateway for texts is up: its status page is linked from the wiki.

A notice that failed on every attempt is in the table `notices_failed`. Set its state back to `new` to send it again, but not for a delivery that is over.

### A manifest is refused

The answer to the shop has the reason. "Too large" nearly always means that the shop sent its whole month. "Wrong number of columns" on every line means that it changed its export. Ask for the old one back, since we agree the columns with each shop in writing.

### The night's deletion was cut short

`retention` deletes no more than its maximum for a night, and goes on the next night. That is how it should be after a large customer has left. Only when the backlog grows for a week, raise the maximum, and tell the database desk before you do.

An account in a dispute is on hold: nothing of it is deleted. The legal desk sends the numbers. Add them the same day, before 01:00.

### An invoice is wrong

Never change an invoice that went out. Finance cancels it with a credit note and starts `billing` again for that account alone. The number of the first one isn't used again.

## Releasing

1. The tests pass, and someone else has read the change.
2. Release to staging on any day before 15:00. Look at the logs of each job after its next run.
3. Release to production from Monday to Thursday before 12:00, never in the week before Christmas.
4. Write the change into `CHANGELOG.md`.

To go back, release the version before. The jobs keep no state of their own, so nothing else has to be undone, apart from what `retention` has deleted.

## People

| Desk | For what | Reach them |
| :-- | :-- | :-- |
| Platform | Hosts, the vault, the scheduler | platform@tarnside.example, and by phone at night |
| Tracing | Lost parcels, silent carriers | tracing@tarnside.example |
| Finance | Invoices, `tools/month_end.py` | finance@tarnside.example |
| Data protection | How long we keep what | privacy@tarnside.example |
| Hall, Calder Road | The belt | The red phone |
