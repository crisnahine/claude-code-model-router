# The rules of the climb, fixed before the first paid run

`run.sh free` freezes this page, the code and the tasks, and each row carries the hash of this page. A change after `main` has begun is a new study.

## The question

In the round 2026-12-27-everyday a plain Opus 5.6 session at medium solved `csv-import-rules` 4 times out of 6 and `sync-loses-edits` 5 times out of 6. Would a stronger model or a higher effort solve them, and which is the cheapest that does? This is a diagnosis and no contest: nothing wins here, and no verdict is given.

## What runs

- **Tasks:** these two, with the very files and checks of that round.
- **Arms:** Opus 5.6 at high and at xhigh, Sonnet 5.6 at high and at xhigh, Fable 5.2 at medium and at high. None has the plugin.
- **Runs:** eight of each task in each arm, 96 in all. A round is every task once in every arm, in an order drawn by a seed, and every run of a round has started before one of the next does.
- **Beside them:** the runs of that round on plain Opus 5.6 and plain Sonnet 5.6, both at medium, six of each task. They aren't run again.
- **Everything else is as it was there:** the request alone, the follow-ups after a failure that a person would see, the sandbox, the list prices. Two limits are wider, since a higher effort takes longer: a session may take 90 minutes instead of 60, and a run ends at $20 instead of $12. No medium run came near either.

## What is no result

A run that met a plan limit, an API or network error (an agent's too), another effort or another model than its arm's in the main conversation, be it for a single reply, a check that broke, a kill, a stop or the ceiling. It is set aside, its money stays on record, and it runs again. Three of the kinds that don't pass by themselves stop the step for a look. The page says how many runs were set aside in each arm.

## The reading

For each task and arm, once `main` is whole. If the ceiling of $400 ends it before that, then over the runs that are there.

- **Solved:** how many of its eight runs the task's check accepts, with the exact (Clopper-Pearson) 95% range.
- **A run:** the mean of what its runs cost at list price, solved or not, follow-ups and agents included.
- **Until solved:** all that its runs cost, shared among those that solved the task. It is what one pays on average who starts anew until it is solved, and can tell when it is.
- **Minutes:** the median time of a run's sessions.

**An arm solves a task reliably** only if it solves it in 8 of 8 runs. That still allows it to fail 31 in 100 times (one-sided 95% limit). What one arm did against another is a hint.

**The disputed line.** 8 of the 11 unsolved runs of `csv-import-rules` in that round miss one thing alone. A customer of the register moves to another country, the row gives no postcode, and the old one fits the new country's shape too. docs/import-rules.md says "It is stored as the shape has it", and the check wants the old one written anew: `110 00` becomes `11000`. One can also read that line as speaking of what a cell says, and leave the old one as it stands. So for this task it is also counted how many runs are **solved but for the disputed line**: the check refuses them, a person saw nothing wrong, and with the other reading of this line the whole check finds no fault. `look.py` does that after the runs. It rebuilds each answer from its row and lists every fault, where the check stops at the first. Such a run counts as unsolved in all other numbers.

Nothing by arm is shown before `main` is whole or its ceiling holds no more: no price, no count of solved runs.

## What it can't show

Two tasks, known to be hard and chosen after their failures were seen. So nothing measured here says how often an arm solves other work, or what it costs there. Nothing here may be used as proof for the plugin.

## What the reading says

| When | The sentence |
| :- | :- |
| arms with 8 of 8 | TASK: solved in N of N runs by ARMS, the cheapest run first. |
| none | TASK: no arm solved it in N of N runs. |
| arms with 8 of 8, the disputed line left out | TASK: solved in N of N runs, or solved but for the disputed line, by ARMS, the cheapest run first. |
| none | TASK: no arm solved it in N of N runs, also not with the disputed line left out. |
| always | N of N still allows an arm to fail N in 100 times (one-sided 95% limit). |
| always | What one arm did against another is a hint: with N runs an arm, even 8 of 8 against 4 of 8 can be chance. |
| always | The rows at medium are from the round 2026-12-27-everyday, N runs an arm, on an earlier day, with the same files and checks. They weren't run again. |
| always | Both tasks were known to be hard and were chosen after their failures were seen. Nothing measured here may be used as proof for the plugin, which no arm had. |
