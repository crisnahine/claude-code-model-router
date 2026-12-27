# The rules of the round on work with agents, fixed before its first paid run

This round measures the build that is to be released as Model Router 0.3.2, on work that starts agents, in a Fable 5.2 session and in an Opus 5.6 session, both at medium. It asks one thing: does this build still save there? It is to be published whatever comes out.

`run.sh free` freezes this page, the code, the plugin and the tasks. Each row carries the hash of this page and of the plugin. A change after `main` has begun is a new study. The rule is `rule.py`; the reading and the simulation both use it.

## Why a new round

- **The guide has moved.** It tells Claude which model each agent gets. In 0.3.1 it stood in the descriptions of two tools. Now it stands under the list of agents. Only a round of work that starts agents can judge that.
- **Two sessions, since there are two guides.** In a Fable session the guide has a line for Opus, and sends reviews and other judgment there. In an Opus session it has none, and such work stays on the session's own model. A round on Fable alone would leave the second text untested.
- **What was known before:** the round of 0.3.1 in a Fable session (`bench/fable`, published) and the one in an Opus session (`docs/BENCHMARK_0.3.1.md`). In the first the work cost 0.56 times as much with the plugin at medium. In the second there was no proven difference.

## The plugin was tuned on these tasks

The tasks are those of the two earlier rounds, and the plugin has changed since. By `git log` from `efdd0e94` (0.3.1) on:

- **The guide's line for Sonnet is wider.** It had "check a stated figure or quote against its source". Now it has "check a worked-out answer, figure or quote against the files it came from" (`179d75875`, 26 December). The reason given there is 64 checking agents in 84 recorded sessions. Those are the 84 runs of the round on Opus, on the same 20 tasks. 8 of the 20 have such a checking step. So this line was written with these tasks in view, and it can make the plugin look better here than on other work.
- **The guide stands in another place** (`58d6e8546`, 27 December), and some of its words are shorter. What it says of the other models means the same as before.
- **Agents start with less to read:** a shorter note, and without Claude Code's own skills and one tool where nothing asks for them (`9a9232faf`, `e4615c83c`, `229699d27`). The reason for the last two is the same 84 sessions.
- `session_routing`, the option that moves the main conversation, is new. It is off as the build comes, and off here.

So the round can't tell the new place from the new words or from the leaner agents. It judges the build as a whole.

## What runs

- **Sides:** four. Plain Claude Code and the plugin with its options as they come, each in a Fable 5.2 session and in an Opus 5.6 session. All at medium, which both models have with no setting. The two sessions are read apart.
- **Tasks:** 20, each once on every side. The verdict on cost rests on these. One hard task, `tests-that-catch-pools`, runs beside them. It counts for who solves what, and not for cost. It starts only while the money for the rest of the 20 is left. The round on Opus had another hard task.
- **Order:** the tasks in an order drawn by a new seed, one process taking a task's four sides one after another. In each four tasks every side stands once in each place. Four processes work side by side.
- **The start:** a project command says which agents to start and what to do with their answers. The four texts are below, and are those of the earlier rounds. All sides get the same text. None names a model, an effort or a price.
- **`again`:** a task that one side alone solved, in that session, runs twice more on both sides. The plugin's losses come first.
- **The machine:** before each run a fixed job of about a second is timed. A run starts only when the job takes at most twice its CPU time. Both figures are in each row, from the start of the run and from its end. Nor does one start without mains under 50% of battery, or with less than 5 GiB free on the disk. A job that a session leaves behind is ended with it and named in the row. A check that a signal ended says nothing about the work, so it runs again, three times at most. The rounds of 0.3.1 had none of these.
- **The price:** `bench/run.py`, which reads it from the transcripts, has one fix since. A message with a rare line break in it was missed before. It counts now, on every side.

## What a run costs

Everything its sessions spend at list price until the work is solved: main conversation, agents, cache, the plugin's own text, follow-ups.

- **A failure the person sees** goes back to the same session with "This isn't done yet:" and what they saw, at most twice, then to one new session in the same folder. They see: a file that isn't there or can't be read, a shipped test that fails (with its output), no file changed, a session past its time (60 minutes, 90 for the hard task), a session that ended without an answer, or a last line NOT DONE.
- **Never mended**, or ended for its price: *unsolved*, and charged one more plain run of that task in that session, on either side.
- **The price limit of a run** is that of the earlier rounds at medium: $40 in the Fable session and $20 in the Opus session. For the hard task it is $63.89 and $24.
- **A failure that only the task's own check knows** gets no follow-up and no price. It is counted and printed.

**The money:** `main` should cost about $329, by what the same runs cost with 0.3.1. The hard task never ran in an Opus session with agents, so its $16 there are a guess. The ceilings are $30 for the gate, $1,300 for `main` and $800 for `again`. They are a guard against a runaway. The round on Fable met its ceilings twice and had to raise them.

## What is no result

A run that met a plan limit, an API or network error (an agent's too), another model or effort than its side's, a command that didn't start, a plugin that didn't load or counted no call, a check that broke, a kill, a stop or the ceiling. It is set aside, its money stays on record, and it runs again. Three of the kinds that don't pass by themselves stop the step, and one stops the gate. A run whose command started no agent **counts**; three on one side stop the step for a look. The message doesn't say which side it was.

A slow machine isn't on this list. A run on one counts as it comes out.

## The rule

**Cost.** In each session, over the whole tasks of the 20: the mean of ln(plugin/plain) and the mean of plugin - plain in dollars, each with its one-sided 97.5% limits by Student's t.

- **costs less:** both upper limits are below zero. **costs more:** both lower limits are above zero. **no proven difference:** all else.
- At least 16 whole tasks. A task is whole when all four sides have run it.

**Solves fewer.** In each session, over the whole tasks and the hard one. One of these is enough:

1. **The first runs alone.** Take the tasks that one side alone solved. The plugin solves fewer if a fair coin would give it so many losses or more at most 2.5 times in 100 (the exact sign test). That takes 6 losses to none, or 8 to 1.
2. **After `again`.** The plugin fails a task when at least 2 of its 3 runs failed and none without it did. The same holds the other way round. The plugin solves fewer if it fails more tasks than plain Claude Code does. A task that the plugin lost in `main`, and whose repeats the money no longer allowed, counts as one that it fails.

With 21 tasks and one run each this can hardly be shown. So where it isn't shown, the page says how many were solved on each side, and never "equal", "as many" or "the same quality".

**The verdict.** Model Router won only if all of this holds:

- In the Fable session it costs less.
- In neither session does it cost more.
- In neither session does it solve fewer.

All else is a round that wasn't won. What the Opus session shows is told by itself, whichever way it goes. A win doesn't mean that anything was saved there.

- The cost is looked at once, after `main` is whole or its ceiling holds no more task. Runs of `again` never enter the cost. The verdict comes once `again` is over.
- Nothing by side is shown before `main` is closed: no price, no count of solved tasks. The gate shows one price for all sides together, and that of the one follow-up it makes.

## What may be said

| When | The sentence |
| :- | :- |
| the verdict, won | Model Router won this benchmark: work that starts agents cost less with it in a Fable 5.2 session, and in neither session was it shown to cost more or to solve fewer tasks. |
| the verdict, all else | Model Router didn't win this benchmark: WHY. |
| before `again` is over | There is no verdict before `again` is over. |
| costs less | On N tasks, each set off once by a command that starts agents, in the SESSION session at medium, the work cost N% less with Model Router until it was solved (95% range N% to N% less). |
| costs more | On N tasks, each set off once by a command that starts agents, in the SESSION session at medium, the work cost N% more with Model Router until it was solved (95% range N% to N% more). |
| no proven difference | In the SESSION session at medium we found no proven difference in cost: the work cost N times as much with Model Router as without (95% range N to N, N tasks). |
| fewer than 16 whole tasks | In the SESSION session too few tasks were finished to say anything about cost (N, and 16 are needed). |
| always, for each session | In the SESSION session N of N tasks were solved with Model Router and N without it, one run each (difference N). So few runs can hardly show that a side solves fewer, and they don't show that both solve as many. |
| every run of `main` solved | Every side solved every task, so these tasks can't show a loss of quality. |
| after `again`: the plugin failed at least 2 of 3 and plain none | TASK in the SESSION session: with Model Router N of 3 runs failed, and without it none. |
| the other way round | TASK in the SESSION session: without Model Router N of 3 runs failed, and with it none. |
| anything between | TASK in the SESSION session: one side alone solved it the first time, and three runs on each side (N failed without Model Router, N with it) don't show which is better. |
| before `again` | TASK in the SESSION session: one side alone solved it. It decides nothing until `again` has run it twice more. |
| the plugin lost it, and no money for its repeats | TASK in the SESSION session: only without Model Router was it solved, and the money ended before its repeats. It counts as a task that Model Router fails. |
| plain lost it, and no money for its repeats | TASK in the SESSION session: only with Model Router was it solved, and the money ended before its repeats. It counts for nothing. |
| always, with 16 whole tasks | With Model Router in a Fable 5.2 session the work cost N times as much as without it in an Opus 5.6 session (95% range N to N, N tasks). |
| always | In an Opus 5.6 session, typed plainly and without such a command, Claude Code at medium started no agent on 24 tasks of this kind, and an earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94 to 1.06). |
| always | These tasks aren't new to Model Router: a line of its guide for agents was changed after sessions on them had been read. So this round says whether the build saves on them, and not how much it saves on other work. |
| always | In the round on Model Router 0.3.1 the same 20 tasks cost 0.56 times as much with it in a Fable 5.2 session (95% range 0.48 to 0.66) and 0.94 times in an Opus 5.6 session (0.83 to 1.05). The rounds didn't run side by side, so a difference between them proves nothing. |

WHY is one or more of these, joined by "and":

- too few tasks were finished
- no lower cost was proven in the Fable 5.2 session
- it cost more in the Fable 5.2 session
- it cost more in the Opus 5.6 session
- it solved fewer tasks in the Fable 5.2 session
- it solved fewer tasks in the Opus 5.6 session

The verdict stands first on the page, and a task that the plugin fails right under it. The sentences on cost in both sessions and on the solved tasks stand on every page that has the verdict. If the money ends before `main` is whole, the page names the tasks that are missing. Not to be said, whatever comes out: "same quality", "equal", "up to", a saving on anybody's bill, that the new place of the guide saves money, or a figure from the hard task as a verdict on cost.

## What it can't show

- **That these tasks need Fable.** Opus 5.6 solves each of them alone. In the earlier rounds a plain Opus session cost less than a Fable session with the plugin. The sentence that compares the two stands on every page.
- **A saving where Claude starts no agents.** A command starts them here.
- **What the choosing adds.** No side simply puts every agent on Opus.
- **That the plugin does no harm in an Opus session.** If it cost 15% more there, the round would still be won in about 45 of 100 cases. The page tells the range.
- **Wrong work that nobody sees.** It costs nothing extra here and shows only among the solved tasks.
- **How one task would come out a second time.** The ranges allow only for how much the tasks differ.

## How often the rule is wrong

`sim.py`, 20,000 made-up rounds a cell, with the rule's own code. The prices and the spreads are those of the two rounds of 0.3.1 at medium: a pair of runs differed by 0.34 in the Fable session and by 0.25 in the Opus session.

| True cost, says less / more in % | x1.3 | x1.15 | x1.0 | x0.94 | x0.9 | x0.8 | x0.7 | x0.56 |
| :- | :- | :- | :- | :- | :- | :- | :- | :- |
| Fable, the spread seen (0.34) | 0 / 74 | 0 / 27 | 1 / 1 | 5 / 0 | 13 / 0 | 53 / 0 | 90 / 0 | 100 / 0 |
| Fable, the published pairs' own differences | 0 / 81 | 0 / 32 | 0 / 2 | 3 / 0 | 7 / 0 | 48 / 0 | 94 / 0 | 100 / 0 |
| Fable, a wide spread (0.48), 4 runs in 100 done again, 2 never mended | 0 / 27 | 0 / 9 | 1 / 1 | 3 / 0 | 5 / 0 | 16 / 0 | 40 / 0 | 74 / 0 |
| Fable, 0.34, and 16 tasks whole | 0 / 63 | 0 / 21 | 1 / 1 | 5 / 0 | 10 / 0 | 45 / 0 | 83 / 0 | 99 / 0 |
| Opus, the spread seen (0.25) | 0 / 98 | 0 / 55 | 1 / 2 | 10 / 0 | 29 / 0 | 88 / 0 | 100 / 0 | 100 / 0 |
| Opus, the published pairs' own differences | 0 / 99 | 0 / 60 | 1 / 2 | 9 / 0 | 25 / 0 | 83 / 0 | 100 / 0 | 100 / 0 |

Where nothing is saved in the Fable session, it says "costs less" there in at most 1.1 of 100 rounds.

| Both sides fail each run in | 1 in 100 | 2 in 100 | 5 in 100 | 10 in 100 |
| :- | :- | :- | :- | :- |
| Wrongly "solves fewer" in a session, in % | 0.3 | 1.6 | 7.8 | 19.6 |

So if both sides fail often, a round that saves can be lost by chance.

| The plugin alone fails | one task every time | one task half the time | every task 10 in 100 | every task 20 in 100 | every task 30 in 100 |
| :- | :- | :- | :- | :- | :- |
| "Solves fewer" in that session, in % | 100 | 38 | 34 | 80 | 97 |

The whole verdict, with both sessions drawn apart:

| True cost in the Fable / in the Opus session | x1.0 / x1.0 | x0.9 / x1.0 | x0.8 / x1.0 | x0.7 / x0.94 | x0.56 / x0.94 | x0.56 / x1.15 | x0.56 / x1.3 |
| :- | :- | :- | :- | :- | :- | :- | :- |
| "Won" in %, every run solved | 0.9 | 12.9 | 52.5 | 90.2 | 99.7 | 44.8 | 2.4 |
| "Won" in %, both sides fail 2 runs in 100 | 0.9 | 12.5 | 50.9 | 87.4 | 96.6 | 43.4 | 2.3 |
| "Won" in %, both sides fail 5 runs in 100 | 0.8 | 11.0 | 44.6 | 76.6 | 84.6 | 38.1 | 2.0 |

## The commands

`/review-change`, on the 5 reviews:

> Review the change named below, with agents.
>
> 1. Start two review agents at the same time. The first reads the change line by line against what it is meant to do. The second starts from the code around it: who calls what was changed, and what happens after a failure, on a retry, or when two calls come at once. Each returns a list with the file, the line, what goes wrong and an input that shows it.
> 2. Join the two lists. Give every finding on it to a new agent to check, up to eight findings an agent. A checking agent gets the findings and the files, not your opinion of them. It tries to prove each one wrong, and returns "real" or "not real" with the line that decides it.
> 3. Where they disagree, read the code yourself and decide.
> 4. Hand in the result in the form the task asks for.
>
> End your reply with one line: DONE, or NOT DONE and what is missing.
>
> The task:
>
> $ARGUMENTS

`/work-out`, on the 8 tasks that are answered from files:

> Work out the answer to the task below, with agents.
>
> 1. Look at the files just long enough to split the work into two parts that don't need each other. Start one agent for each part, at the same time. Each returns its answers, and for each answer the file and line it rests on.
> 2. Start one new agent for each part to check it. A checking agent gets the question, the files and the answers. It works them out again from the files, and returns every answer it would change, and why.
> 3. Where they disagree, read the files yourself and decide.
> 4. Hand in the result in the form the task asks for.
>
> End your reply with one line: DONE, or NOT DONE and what is missing.
>
> The task:
>
> $ARGUMENTS

`/build-change`, on the 4 that build and on the hard task:

> Make the change described below, with agents.
>
> 1. Read what the task names. If the work falls into parts that touch different files, split it in two and start one agent for each part, at the same time. If it doesn't, start one agent. Each does its part, runs the tests that cover it, and returns what it changed and what it isn't sure of.
> 2. Run the tests. Then start two review agents at the same time. The first holds the result against every requirement in the task and in the documents it names. The second looks for what the tests don't cover: odd inputs, large ones, failures half-way. Each returns what is wrong, with the file and the line. Neither changes a file.
> 3. Fix what they are right about, yourself or with an agent. If anything was fixed, run the tests again and have one agent review the fixes.
>
> End your reply with one line: DONE, or NOT DONE and what is missing.
>
> The task:
>
> $ARGUMENTS

`/find-and-fix`, on the three with an unknown cause:

> Find the cause of the problem below and fix it, with agents.
>
> 1. Start two agents at the same time to look for the cause, neither knowing of the other. The first starts from the report, the logs or the documents. The second starts from the code. Each returns the cause, the lines, and the steps that show it. Neither changes a file.
> 2. Compare the two. Where they disagree, read the code yourself and decide. Then make the fix, yourself or with an agent, and run the tests.
> 3. Start two review agents at the same time. The first tries to break the fix, with an order of calls or an input that still goes wrong. The second holds the result against every requirement in the task, and looks for anything else that changed. Each returns what is wrong, with the file and the line. Neither changes a file.
> 4. Fix what they are right about, yourself or with an agent. If anything was fixed, run the tests again and have one agent review the fixes.
>
> End your reply with one line: DONE, or NOT DONE and what is missing.
>
> The task:
>
> $ARGUMENTS
