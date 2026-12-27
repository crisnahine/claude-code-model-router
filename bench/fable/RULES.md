# The rules of the benchmark in a Fable session, fixed before its first paid run

It is the round of 26 December in an Opus 5.6 session (`results/2026-12-24-real`) once more: the same plugin (0.3.1 as released), tasks, checks, commands and rule. That round found no proven difference in cost. What differs here is written under "What is different", and each result is published beside the other, whatever comes out.

`run.sh free` freezes this page, the code, the plugin and the tasks. Each row carries the hash of this page and of the plugin. A change after `main` has begun is a new study. The rule is `rule.py`; the reading and the simulation both use it.

## What is different

- **The session runs on Fable 5.2.** Without the plugin its agents run on Fable too. With it the plugin asks for Opus 5.6 where judgment is needed and for Sonnet 5.6 where the work is settled.
- **Why this question.** Fable costs twice as much as Opus, but for cache reads, so an agent on a cheaper model saves more there. The question was chosen after the round on Opus was read. The tokens of that round at Fable's prices let expect about 0.6 times the cost. That is a forecast and stands on no page as a result.
- **The hard task** is `tests-that-catch-pools`: Sonnet 5.6 alone solved it in 2 of 5 runs and Opus 5.6 in 5 of 5. The one of the Opus round, on security, is out, because a safeguard for security work can move a session to another model.
- **Money:** a run may cost $40, or three times the expected price where that is more. The ceilings are higher, since the prices are. A session is looked at every 5 seconds, so what it spends between two looks can pass a ceiling.
- **What it can't show:** Opus 5.6 solves each of these tasks alone. So the round can't tell what Fable can do and Opus can't, and the page has to say so.

## What runs

- **Arms:** plain Claude Code and the plugin, each in a Fable 5.2 session at medium (no setting, as it comes) and at xhigh. Medium and xhigh are read apart.
- **Tasks:** 20, each once in every arm. The verdict on cost rests on these. 16 are from the repository. 4 were written on 24 December as hard ones and screened (`results/2026-12-24-screen`): alone at medium Haiku 5.5 fails them and Opus 5.6 solves them, 5 of 5 each, so they show it if a weaker model's work gets through. One hard task runs beside them and is read apart: it shows who solves what, and starts only while the money for the rest of the 20 is left. The other hard ones written that day are out, since Haiku solved them 3 of 3.
- **Order:** the tasks in an order drawn by the seed, one process taking a task's four arms one after another. In each four tasks every arm stands once in each place.
- **The start:** a project command says which agents to start and what to do with their answers. The four texts are below. All arms get the same text. None names a model, an effort or a price.
- **`again`:** a task that one side alone solved, at that effort, runs twice more on both sides. The plugin's losses come first.
- **`levels`** ran before the release, by a rule of its own (`results/2026-12-24-levels/RESULT.md`): single agents on 8 lists, three runs each at medium. Whole answers: Haiku 21 of 24, Sonnet 24, Opus 24. It decides nothing in `main`.

## What a run costs

Everything its sessions spend at list price until the work is solved: main conversation, agents, cache, the plugin's own text, follow-ups.

- **A failure the person sees** goes back to the same session with "This isn't done yet:" and what they saw, at most twice, then to one new session in the same folder. They see: a file that isn't there or can't be read, a shipped test that fails (with its output), no file changed, a session past its time (60 minutes, 90 for a hard task), a session that ended without an answer, or a last line NOT DONE.
- **Never mended**, or ended for its price ($40, or three times the expected price where that is more): *unsolved*, and charged one more plain run of that task at that effort, in either arm.
- **A failure that only the task's own check knows** gets no follow-up and no price. It is counted and printed.

## What is no result

A run that met a plan limit, an API or network error (an agent's too), another model or effort than its arm's, a command that didn't start, a plugin that didn't load or counted no call, a check that broke, a kill, a stop or the ceiling. It is set aside, its money stays on record, and it runs again. Three of the kinds that don't pass by themselves stop the step, and one stops the gate. A run whose command started no agent **counts**; three in one arm stop the step for a look.

## The rule

For each effort, over the whole tasks of the 20: the mean of ln(plugin/plain) and the mean of plugin - plain in dollars, each with its one-sided 97.5% limits by Student's t.

- **costs less:** both upper limits are below zero. **costs more:** both lower limits are above zero. **no proven difference:** all else.
- One look, after `main` is whole or its ceiling holds no more task. At least 12 whole tasks.
- Runs of `again` never enter the cost.
- Nothing by arm is shown before that look: no price, no count of solved tasks. The gate shows what xhigh costs without the plugin, and the price it expects.

## What may be said

| When | The sentence |
| :- | :- |
| costs less | On N tasks, each set off once by a command that starts agents, in a Fable 5.2 session at EFFORT, the work cost N% less with Model Router until it was solved (95% range N% to N% less). |
| costs more | On N tasks, each set off once by a command that starts agents, in a Fable 5.2 session at EFFORT, the work cost N% more with Model Router until it was solved (95% range N% to N% more). |
| no proven difference | At EFFORT we found no proven difference in cost: the work cost N times as much with Model Router as without (95% range N to N, N tasks). |
| fewer than 12 whole tasks | At EFFORT too few tasks were finished to say anything about cost (N, and 12 are needed). |
| always, the plugin at xhigh against plain at medium | With Model Router in a session at xhigh the work cost N times as much as without it in a session at medium, which is what Claude Code starts with (95% range N to N, N tasks). |
| always | In an Opus 5.6 session, typed plainly and without such a command, Claude Code at medium started no agent on 24 tasks of this kind, and an earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94 to 1.06). |
| every run in every arm solved | Every arm solved every task, so these tasks can't show a loss of quality. |
| a task that decided, after `again`: the plugin failed at least 2 of 3 and plain none | TASK at EFFORT: with Model Router N of 3 runs failed, and without it none. |
| the other way round | TASK at EFFORT: without Model Router N of 3 runs failed, and with it none. |
| anything between | TASK at EFFORT: one side alone solved it the first time, and three runs on each side (N failed without Model Router, N with it) don't show which is better. |
| before `again` | TASK at EFFORT: one side alone solved it. It decides nothing until `again` has run it twice more. |

A task that the plugin fails stands first on the page. The sentence on xhigh against medium stands on every page that has one on cost. Not to be said, whatever comes out: "same quality", "equal", "up to", a saving on anybody's bill, or a figure from the hard tasks as a verdict on cost.

## How often the rule is wrong

`sim.py`, 20,000 studies a cell, with the rule's own code. With 16 tasks the first two lines were 2 / 2, 62, 96 and 100 at 0.32, and 2 / 2, 31, 68 and 94 at 0.48, as in the review.

| True cost, says less / more in % | x1.3 | x1.15 | x1.0 | x0.9 | x0.8 | x0.7 | x0.6 |
| :- | :- | :- | :- | :- | :- | :- | :- |
| the review's spread (0.32) | 0 / 89 | 0 / 38 | 1 / 2 | 18 / 0 | 70 / 0 | 98 / 0 | 100 / 0 |
| the draft's spread (0.48) | 0 / 55 | 0 / 19 | 1 / 2 | 9 / 0 | 36 / 0 | 75 / 0 | 97 / 0 |
| 0.48, 4 runs in 100 done again | 0 / 44 | 0 / 15 | 1 / 2 | 8 / 0 | 28 / 0 | 62 / 0 | 88 / 0 |
| 0.48, 4 done again and 2 never mended | 0 / 33 | 0 / 12 | 1 / 2 | 6 / 0 | 20 / 0 | 46 / 0 | 72 / 0 |
| 0.48, 4 done again, and the money ends after 15 tasks | 0 / 32 | 0 / 11 | 1 / 2 | 6 / 0 | 22 / 0 | 50 / 0 | 79 / 0 |

A false "less" at one effort or the other, where nothing is saved: at most 2.9%.

| Both sides fail each task in | 1 in 100 | 2 in 100 | 5 in 100 | 10 in 100 |
| :- | :- | :- | :- | :- |
| The page wrongly names a task that the plugin fails, in % | 0.8 | 3.0 | 16.3 | 44.0 |

| On one task the plugin alone fails in | 25 in 100 | 50 in 100 | 75 in 100 | 100 in 100 |
| :- | :- | :- | :- | :- |
| The page names it, in % | 11 | 37 | 71 | 100 |

In the round on Opus a pair of runs differed by 0.25 at medium and 0.37 at xhigh. A saving of 20% can be missed at xhigh, and so can a plugin that costs 15% more.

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
