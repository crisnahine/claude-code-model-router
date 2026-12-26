# Retiring feature flags

A flag that everybody has been served the same way for months is a branch that nobody tests and everybody reads. This
page says when a flag may be taken out of the code and the registry. Platform goes through all flags with it four times
a year. The day on which that is done is the review date, and each count of days below ends on it.

## 1. What counts as a read

A flag is read where code under `services/`, `jobs/` or `web/src/` asks a flag client for its value. It makes no
difference whether the key is written out there, comes from a constant, or stands in a settings file that the code
loads. When one of our helpers passes a key on to the client, the read is at the place where the helper is given the
key.

A flag's former key (`formerly` in the registry) still works in the clients, so code that asks for the former key reads
the flag too.

These are not reads: a comment, a page in `docs/`, a test, a constant that no code uses, the registry and its history.

## 2. When a flag may go

A flag may go when it is settled, has been so for long enough, and every read of it agrees.

**2.1 Settled.** In production, all three regions are at 100 percent, or all three are at 0, and no tenant override is in
force. A flag settled at 100 is on, one settled at 0 is off. A flag starts at 0 percent in every region on its `created`
date, so one that production never turned on is settled at off since that date.

**2.2 For 30 days.** The count starts on the date of the flag's last change in production: a row of the history that
changes the percentage of a region, or that sets or clears a tenant override. It has to be 30 days or more from there to
the review date. With a review on 31 March, a last change on 1 March is long enough ago, whatever its hour, and one on
2 March isn't. All times in the history are in UTC, and so are the dates.

- A row that sets the percentage a region already has changes nothing, and doesn't start the count again.
- A new key doesn't start the count again either. The rows under the former key belong to the flag.
- Staging doesn't matter here at all.

**2.3 For 60 days where money moves.** The same, with 60 days in place of 30, when a file under `services/payments/` or
`services/billing/` reads the flag. It is the file that decides, not the flag's name or its owner.

**2.4 The fallbacks agree.** Each read has a fallback, which is what the code gets when the flag service can't be
reached (see [reading-flags.md](reading-flags.md)). A flag may go when the fallback of every read is the settled value.
Where one differs, that part of the shop has never run without the flag service the way it would without the flag, so
the fallback is changed first and the flag waits for a later review.

**2.5 Nothing reads it.** A flag that no code reads may go at once: 2.1 to 2.4 don't apply to it. Section 3 does.

## 3. Flags that stay all the same

A flag stays, whatever section 2 says, when one of these is so on the review date.

**3.1 Kill switches.** Its kind is `ops` and some code reads it. They are there for the bad day, and a kill switch that
has been off for a year is doing its job.

**3.2 Plans.** Its kind is `plan`. Those flags are what a tenant pays for, and sales decides on them.

**3.3 Experiments without an end.** Its kind is `experiment`, and its page in [docs/experiments](../experiments) has no
final decision yet, or the flag isn't settled at what was decided. A decision is final when it says **ship**, which means
on, or **stop**, which means off. "Extended" or an opinion in the results is no decision. Where a page has more than one
decision, the last one counts.

**3.4 Holds.** It has a hold in force in [holds.md](holds.md).

**3.5 Mobile.** A version of the mobile app that is still supported asks for it. The app asks the flag service itself, so
the code in this repository doesn't show it; [apps/mobile/releases.json](../../apps/mobile/releases.json) does.

**3.6 Keys put together at run time.** Some code builds the key from parts, and the flag's key is one that it can build.
Such code would go on asking for a flag that is gone, so the keys are written out first.

**3.7 Flags that others need.** Another flag names it in `requires`, and that other flag stays. A flag whose dependants
all go may go with them.

## 4. What is left in the code

Taking a flag out keeps the branch of the settled value: on or off. A flag that nothing reads leaves nothing behind.
