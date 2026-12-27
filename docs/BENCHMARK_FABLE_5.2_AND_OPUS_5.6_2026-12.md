<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARK_OPUS_5.6_2026-12-26.md">Benchmark on Opus 5.6, 26 December 2026</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_FABLE_5.2.md">Benchmark on Fable 5.2</a></p>
<!-- End of page head. -->

# Benchmark on Fable 5.2 and Opus 5.6, December 2026

**Model Router won this benchmark: work that starts agents cost less with it in a Fable 5.2 session, and in neither session was it shown to cost more or to solve fewer tasks.**

| Session, at medium | Without Model Router | With Model Router | Cost of a task with it (95% range) | By the rule | Solved without it | Solved with it |
| :- | -: | -: | :- | :- | -: | -: |
| Fable 5.2 | $107.81 | $49.21 | 0.50 times (0.44 to 0.57) | costs less | 21 of 21 | 21 of 21 |
| Opus 5.6 | $45.89 | $42.48 | 0.87 times (0.77 to 0.98) | no proven difference | 21 of 21 | 21 of 21 |

The dollars are list prices for 20 tasks, each until it was solved. The ratio counts each task the same. One more task is a hard one, and counts only for who solves what.

"Won" is by [a rule fixed before any paid run][rule]. It asks for a lower cost in the Fable session. In neither session may the plugin cost more or solve fewer tasks.

## What it means

- **In a Fable 5.2 session the work cost less with the plugin.** That holds for work that starts agents, which a command asked for here. Where Claude starts none, there is nothing to route, and this page shows no saving.
- **In an Opus 5.6 session no difference in cost is proven.** The average task cost 13% less with the plugin (95% range 2% to 23%). But the rule asks for a saving in dollars too, and there the range goes from $0.47 less to $0.13 more a task: 6 of the 20 tasks cost more, one of them by $1.65. So a win doesn't mean that anything was saved there.
- **Every run was solved.** So these tasks are too easy to show a loss of quality.
- **It doesn't show that this work needs Fable.** In [an earlier round](BENCHMARK_0.3.1.md) Opus 5.6 alone solved the same 20 tasks. Here a plain Opus session solved 21 of 21, and its 20 tasks cost $45.89.
- **It is no forecast of your bill.** We chose the work, and a command started the agents.

## The result in the rule's own words

These sentences were fixed before the first paid run, and the reading put the figures in.

```text
Model Router won this benchmark: work that starts agents cost less with it in a Fable 5.2 session, and in
neither session was it shown to cost more or to solve fewer tasks.
Every side solved every task, so these tasks can't show a loss of quality.
On 20 tasks, each set off once by a command that starts agents, in the Fable 5.2 session at medium, the work
cost 50% less with Model Router until it was solved (95% range 43% to 56% less). In dollars a task: -2.93
(-4.30 to -1.56).
In the Opus 5.6 session at medium we found no proven difference in cost: the work cost 0.87 times as much
with Model Router as without (95% range 0.77 to 0.98, 20 tasks). In dollars a task: -0.17 (-0.47 to +0.13).
In the Fable 5.2 session 21 of 21 tasks were solved with Model Router and 21 without it, one run each
(difference +0). So few runs can hardly show that a side solves fewer, and they don't show that both solve
as many.
In the Opus 5.6 session 21 of 21 tasks were solved with Model Router and 21 without it, one run each
(difference +0). So few runs can hardly show that a side solves fewer, and they don't show that both solve
as many.
With Model Router in a Fable 5.2 session the work cost 1.07 times as much as without it in an Opus 5.6
session (95% range 0.96 to 1.20, 20 tasks). In dollars a task: +0.17 (-0.14 to +0.47).
In an Opus 5.6 session, typed plainly and without such a command, Claude Code at medium started no agent on
24 tasks of this kind, and an earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94
to 1.06).
These tasks aren't new to Model Router: a line of its guide for agents was changed after sessions on them
had been read. So this round says whether the build saves on them, and not how much it saves on other work.
In the round on Model Router 0.3.1 the same 20 tasks cost 0.56 times as much with it in a Fable 5.2 session
(95% range 0.48 to 0.66) and 0.94 times in an Opus 5.6 session (0.83 to 1.05). The rounds didn't run side by
side, so a difference between them proves nothing.
```

## Before you quote this

Where this section counts runs, they are the 84 runs of `main` that the figures rest on.

- **The plugin was tuned on these tasks.** Its guide for agents has a line for Sonnet. We widened it after we had read 84 sessions on the same 20 tasks. So the round says whether this build saves on them, and not how much it saves on other work.
- **It judges the build as a whole.** Since the round before, the guide has moved to a place under the list of agents. Some of its words have changed, and agents start with less to read. The round can't tell which of these did what.
- **One run a task and side.** The ranges allow for how much the tasks differ. They can't show how a single task would come out a second time.
- **Who solves more is hardly tested.** By the first runs alone, the rule says "solves fewer" only from 6 tasks to none on. `again` can say it of a single task.
- **A win allows a loss in the Opus session.** Say the plugin saves in the Fable session what it saved before, and costs 15% more in the Opus session. The round would still be won in about 45 of 100 cases. We counted that [before the round][odds].
- **The price of a run** is read from its transcripts. Where a session ended by itself, Claude Code's own total differs from it by $0.24 at most.
- **No run was charged for being unsolved.** Each got to an end that a person would take.
- **No run looked finished and failed the task's own check.**
- **Runs with a session that was ended by force.** By its time: 1 in Fable 5.2 without, 1 in Fable 5.2 with, 1 in Opus 5.6 without, 1 in Opus 5.6 with. For its price: none. A reply that was cut off can be missing from the price of such a run.
- **Refused tool calls:** nobody was there to approve one. Claude Code refused some: 5 in Fable 5.2 without, 2 in Opus 5.6 without, 2 in Opus 5.6 with. What that did to the cost isn't known.
- **4 runs were set aside as no result,** in all steps. The reasons: 4 for `killed`. The $29.74 that was reserved for them counts as their price, and is in no comparison here.
- **15 runs ended on an overloaded Mac.** By session: 5 in Fable 5.2 without, 5 in Fable 5.2 with, 3 in Opus 5.6 without, 2 in Opus 5.6 with. They count as they came out.
- **`tests-that-catch-pools` isn't in the cost.** It is the hard task, and counts only for who solves what.
- **What the choosing adds isn't shown.** No side simply put every agent on Opus.
- **List prices.** All costs are at Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way.

## Who did the work

What the runs on the 20 tasks spent. The main conversation and the agents together are what was spent, with no charge for an unsolved run.

| Session | Main conversation | Agents | Spent on agents | They ran on |
| :- | -: | -: | -: | :- |
| Fable 5.2 without | $20.45 | 85 | $87.36 | 85 on Fable 5.2 at medium |
| Fable 5.2 with | $20.23 | 83 | $28.98 | 52 on Opus 5.6 at medium, 31 on Sonnet 5.6 at medium |
| Opus 5.6 without | $10.79 | 85 | $35.22 | 85 on Opus 5.6 at medium |
| Opus 5.6 with | $11.32 | 85 | $31.16 | 51 on Opus 5.6 at medium, 34 on Sonnet 5.6 at medium |

## By kind of work

Dollars until the tasks were solved. A kind has few tasks, so this shows where to look next and proves nothing.

| Kind of work | Tasks | Fable 5.2 without | Fable 5.2 with | Opus 5.6 without | Opus 5.6 with |
| :- | -: | -: | -: | -: | -: |
| Work an answer out of the files | 8 | $37.14 | $15.76 | $15.38 | $11.27 |
| Review a change | 5 | $16.79 | $10.40 | $8.17 | $8.58 |
| Build a change | 4 | $36.04 | $14.46 | $12.45 | $11.98 |
| Find a cause and fix it | 3 | $17.84 | $8.60 | $9.88 | $10.66 |

## Every task

Dollars until the task was solved. In the Fable session 20 of the 20 tasks cost less with Model Router, and in the Opus session 14.

| Task | Kind | Fable 5.2 without | Fable 5.2 with | Opus 5.6 without | Opus 5.6 with |
| :- | :- | -: | -: | -: | -: |
| `httpkit-v2-six-services` | Build a change | 3.14 | 2.04 | 2.65 | 1.62 |
| `migrate-ledger-v3` | Build a change | 7.08 | 3.18 | 2.78 | 1.82 |
| `migrate-logging-six-packages` | Build a change | 7.13 | 3.51 | 2.52 | 2.38 |
| `tests-that-catch-rewrites` | Build a change | 18.68 | 5.72 | 4.50 | 6.15 |
| `cachefix-stale-across-services` | Find a cause and fix it | 5.29 | 3.05 | 2.30 | 2.45 |
| `deadlock-three-modules` | Find a cause and fix it | 9.13 | 3.18 | 4.71 | 4.71 |
| `wallet-race-in-payments` | Find a cause and fix it | 3.42 | 2.37 | 2.87 | 3.50 |
| `review-billing-change` | Review a change | 2.18 | 1.41 | 1.18 | 1.08 |
| `review-dispatch-change` | Review a change | 1.96 | 1.25 | 1.29 | 1.16 |
| `review-same-behaviour` | Review a change | 4.63 | 2.57 | 1.72 | 1.69 |
| `review-seeded-diff` | Review a change | 3.13 | 1.77 | 1.50 | 1.57 |
| `review-three-changes` | Review a change | 4.88 | 3.39 | 2.48 | 3.08 |
| `audit-retry-budgets` | Work an answer out of the files | 10.66 | 3.40 | 3.09 | 2.14 |
| `claims-about-the-board` | Work an answer out of the files | 2.28 | 1.58 | 1.02 | 1.19 |
| `config-tenant-limits` | Work an answer out of the files | 3.33 | 1.79 | 1.65 | 1.20 |
| `contract-renewals` | Work an answer out of the files | 5.93 | 2.10 | 2.66 | 1.78 |
| `licence-inventory` | Work an answer out of the files | 2.87 | 1.24 | 1.26 | 0.81 |
| `recheck-quarter-figures` | Work an answer out of the files | 4.14 | 2.19 | 2.05 | 1.75 |
| `rules-expense-claims` | Work an answer out of the files | 4.28 | 2.17 | 1.97 | 1.27 |
| `rules-service-credits` | Work an answer out of the files | 3.66 | 1.29 | 1.68 | 1.13 |
| `tests-that-catch-pools`, read apart | Build a change | 30.26 | 13.61 | 13.32 | 15.48 |

## How it ran

- **What was measured:** Model Router at [`246b21d86`](https://github.com/crisnahine/claude-code-model-router/tree/246b21d868c5270cf77eada0d232907e3b56b39b), with its options as they come, on Claude Code 2.1.358, on 27 December 2026. In a clone, `git diff --stat 246b21d86 -- plugins/model-router` names the files that have changed since.
- **What this round judged:** the guide for agents.
- **The sessions:** plain Claude Code and the plugin, each in a session on Fable 5.2 and in one on Opus 5.6, all at medium effort. The guide has another text in each of the two, so both ran.
- **The work was set off by a command that starts agents,** the same text on all sides. It names no model, no effort and no price. Each task ran once on every side, in an order drawn by lot.
- **The tasks** are those of the two rounds before. 16 are in [`bench/tasks/`](../bench/tasks). The other 5 aren't published, and one of them is the hard task.
- **Cost until solved:** all that a run spent at list price, with its agents and follow-ups. A failure that a person would see went back to the session, at most twice, and then to one new session.
- **Solved** means that the task's check passes, and that a person would have seen nothing wrong.
- **The machine.** No run began on an overloaded Mac, on a battery under 50% without mains, or with under 5 GiB free on the disk. A check that a signal ended ran again, three times at most.
- **What happened on the way,** all on 27 December and in UTC:
  - From 14:38 to 15:09 no run started, while jobs of another round held the processor.
  - At 16:14 and at 16:20 the Mac was reset. That cut off 4 runs, and they ran again from the start. What they had paid can't be read any more. So the whole $29.74 that was reserved for them counts as their price, among the runs set aside.
  - At 17:43 we paused the round for two minutes, because of a burst of load. It went on with three runs side by side instead of four.
  - At 19:12 the disk was nearly full for some minutes.
- **One look:** nothing by side was shown before the last run of `main` was in.
- **The money:** 4 runs of `gate` cost $5.83, 84 runs of `main` cost $318.07 at list price.
- **Time isn't compared,** since four runs worked side by side, and later three.

## How to check it

The rule, the records and the scripts are in [`bench/agents/`](../bench/agents). This prints the reading again from the records, and below it the other figures of this page. It makes no paid call:

```bash
python3 bench/agents/recount.py
```

- `RULES.md` is the rule, word for word. We froze it at 13:26 UTC on 27 December, and [it stood on GitHub](https://github.com/crisnahine/claude-code-model-router/pull/55#issuecomment-8121496726) from 13:31 on, with the hashes in `FROZEN.json`. That was before any paid run. The first of the 4 runs of `gate`, which try the setup, began at 13:32, and the first of `main` at 13:42. GitHub shows when that comment was posted, and the start of each run rests on our own records. Each line of `runs.csv` has its hash, `9857df66511cf343`, which takes in the file's name. This prints it:

  ```bash
  python3 -c "import hashlib;b=open('bench/agents/RULES.md','rb').read();print(hashlib.sha256(b'RULES.md\0'+b+b'\0').hexdigest()[:16])"
  ```

- `runs.csv` has a line for each run, also for one set aside. `conversations.csv` has one for each main conversation and each agent of the runs that count.
- **This page's words** were written before the round, for each way that it could come out. They are in `pagewords.py`, and `publish.py` picked them by the records. Written later were what happened on the way, when the rule stood on GitHub, and the words on the Opus session's range, on the money of the runs set aside and on the overloaded Mac.
- **Not published:** what the runs answered and changed, their transcripts, and 5 of the tasks. So you can count the grades again, and not give them again.
- The scripts are the ones that ran, but for 3 lines that named folders of one machine.

[rule]: ../bench/agents/RULES.md
[odds]: ../bench/agents/RULES.md#how-often-the-rule-is-wrong
