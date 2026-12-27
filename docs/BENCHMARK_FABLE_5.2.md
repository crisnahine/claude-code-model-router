<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md">Benchmark on Fable 5.2 and Opus 5.6, December 2026</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_0.3.1.md">Benchmark of 0.3.1</a></p>
<!-- End of page head. -->

# Benchmark on Fable 5.2

**In a Fable 5.2 session, an earlier version of Model Router beat Claude Code without it on cost, in December 2026. Work that starts agents cost 44% less a task at medium effort, and 70% less at xhigh.** By the rule we had fixed before the first paid run, the verdict is "costs less" at both efforts.

| Fable 5.2 session | Without Model Router | With Model Router | Cost of a task with it (95% range) | Solved without it | Solved with it |
| :- | -: | -: | :- | -: | -: |
| At medium | $117.24 | $61.58 | 44% less (34% to 52%) | 20 of 21 | 21 of 21 |
| At xhigh | $459.14 | $116.63 | 70% less (63% to 75%) | 19 of 21 | 21 of 21 |

The dollars are list prices for 20 tasks, each until it was solved. The percentages give each task the same weight. The 21st task is a hard one, and counts only for who solves what.

The table counts the first run of each task. [Three tasks ran twice more](#the-three-tasks-that-one-side-alone-solved), since one side alone had solved them. Of the 6 repeats on each side, 3 failed without Model Router and none with it.

- **Why it cost less:** the agents. Without the plugin they run on Fable too, at the session's effort. With it they ran on Opus 5.6 and Sonnet 5.6, at medium effort in both kinds of session. Fable's list price is twice that of Opus and four times that of Sonnet, but for cache reads. Your own conversation stays on Fable.
- **For whom it holds:** people who start agents from a Fable session. A command that starts agents set off each task here. Where Claude starts none, there is nothing to route, and this page shows no saving.
- **What it doesn't show:** that these tasks need Fable. Opus 5.6 alone solves each of them, and a plain Opus session cost less still.

## Before you quote this

Some figures here were worked out after the result was known. By themselves they prove nothing.

- **Opus 5.6 alone solves each of these tasks.** So the round doesn't show that anybody needs Fable for them. In [the round on Opus](BENCHMARK_0.3.1.md) a session without the plugin solved the same 20 tasks for $47.93 at medium and $83.82 at xhigh. A Fable session with Model Router cost $61.58 and $116.63. No rule compared the two rounds. If Opus is good enough for your work, an Opus session is the cheaper choice.
- **The question was chosen after the round on Opus had been read.** That round had the same plugin, commands and rule, and found no proven difference in cost. Its cost was 0.94 times at medium (95% range 0.83 to 1.05), and 0.80 times at xhigh (0.67 to 0.95) but with more dollars in all. This result stands beside it and doesn't replace it.
- **It doesn't show what the choosing adds.** No side simply put every agent on Opus. At xhigh the agents differ in model and in effort, and the round can't tell the two apart.
- **The money limit was raised during the round**, from $760 to $1,100, with 21 of 84 runs on record. They had cost 1.9 times their forecast, so the old limit would have left tasks out. Known by then were the sum over all sides together, the dearest run, and how many sessions had met their time or price limit. Nothing had been read by side ([the amendment](../bench/fable/AMENDMENT-1.md)).
- **The two unsolved runs at xhigh show cost, and not wrong answers.** They are `migrate-ledger-v3` and `deadlock-three-modules` without Model Router. What they left passes the hidden check, but they were ended for their price, at $40.73 and $40.91, before they said they were done. The limit was $40 a run, or three times the expected price where that is more, on both sides.
- **How they are charged:** the rule adds one more run of the task without the plugin. Here that is the same run once more, so they count as $81.46 and $81.81. [Without that](#the-same-figures-without-the-unsolved-runs) the saving in dollars is smaller, and the verdict stays.
- **A session stopped at its time** (60 minutes, or 90 for the hard task) goes on with a follow-up. On the 20 tasks that happened to 6 sessions without Model Router, 5 of them at xhigh, and to 1 with it, at xhigh.
- **How a stopped session is priced:** from its transcripts at list price, as every run is. A reply that was cut off can be missing there. Where a run's last session ended by itself, Claude Code's own total agrees to the cent, but for three of the 84 runs, each with a stopped session. All three are without Model Router, and here they count for less. We haven't found out why.
  - One of them is in the cost: `tests-that-catch-rewrites` at xhigh, with $47.99 here and $49.98 there. The other two are `tests-that-catch-pools`, with $1.08 less at medium and $0.66 less at xhigh.
  - The two runs that were ended for their price have no total of Claude Code's own.
- **`tests-that-catch-pools` isn't in the cost.** It is the hard task. Without Model Router at medium its check failed: the tests that the run wrote turn down a right version of the code. The session had ended with DONE, so a person would have seen nothing wrong.
- **One run of that task met its time limit twice: the one with Model Router at xhigh.** Its three sessions took 90, 90 and 19 minutes. The last ended at 05:01 UTC on 27 December, or 13:01 on that Mac's clock. The Mac was overloaded for part of that time, also by other work of ours. In the other three setups the first session met its 90 minutes too, and the second finished. The run counts as it came out: solved, for $35.46, against $48.96 without the plugin.
- **Refused tool calls:** nobody was there to approve one. Claude Code refused 45 without Model Router, 3 at medium and 42 at xhigh, and 13 with it, 3 and 10. The runs' own records name 50 of these 58. The other 8 are in the transcripts of sessions that were stopped.
- **What the refusals did to the cost isn't known.** On the 7 tasks where nothing was refused at xhigh on either side, the runs with Model Router spent 0.38 times as much (95% range 0.32 to 0.45). On all 20 it was 0.33. The rule asks for 12 tasks, so 7 are too few to say. At medium 16 tasks had no refusal, and it was 0.56 times there, as on all 20.
- **42 runs were set aside and run again**, 21 on each side, not counting the repeats. Of these, 36 met a limit of the plan that paid, 3 met the old money limit, 2 were stopped, and 1 gave no result. Of the 36, 30 ended within seconds and spent nothing. The other 12 runs cost $172.32, which is in no comparison here.
- **The login was changed twice**, after 40 and after 78 of the 84 runs, each time since it had met its weekly limit.
- **One run a task and side in the cost.** The ranges allow for how much the tasks differ. They can't show how a single task would come out a second time. The repeats of three tasks aren't in the cost.
- **In a plain Fable conversation this saving isn't shown.** In an earlier round, without a command that starts agents, Claude Code started none and the plugin changed nothing. That was in an Opus session, and [the rule's own sentence](#the-result-in-the-rules-own-words) says how it came out.
- **xhigh with the plugin is no saving against plain medium.** With Model Router at xhigh the work cost 1.01 times as much as without it at medium (95% range 0.85 to 1.21). That proves no difference either way. With the plugin on both sides, each of the 20 tasks cost more at xhigh than at medium, $116.63 against $61.58 in all.
- **It measured an earlier version, and the plugin has changed since.** Now agents start with less to read, and the guide that Claude picks models by has changed. [The round of December 2026](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md) measured a newer build in a Fable session.
- **List prices.** All costs are at Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way, so this says nothing about anybody's bill.

## The three tasks that one side alone solved

The rule runs such a task twice more on both sides. This is what it says of the three runs on each side:

- deadlock-three-modules at xhigh: without Model Router 3 of 3 runs failed, and with it none.
- migrate-ledger-v3 at xhigh: one side alone solved it the first time, and three runs on each side (1 failed without Model Router, 0 with it) don't show which is better.
- tests-that-catch-pools at medium: without Model Router 2 of 3 runs failed, and with it none.

The side that solved it the first time was the one with Model Router each time. Of the 6 repeats on each side, 3 failed without Model Router and none with it. The repeats never enter the cost.

These are all the failed runs, the first ones and the repeats:

| Task | Run | Model Router | How it ended | What it left |
| :- | :- | :- | :- | :- |
| `deadlock-three-modules` at xhigh | First | Without | For its price, at $40.91 | Passes the check |
| `deadlock-three-modules` at xhigh | Second | Without | For its price, at $40.70 | Passes the check |
| `deadlock-three-modules` at xhigh | Third | Without | For its price, at $41.26 | Passes the check |
| `migrate-ledger-v3` at xhigh | First | Without | For its price, at $40.73 | Passes the check |
| `tests-that-catch-pools` at medium | First | Without | By itself | Fails the check |
| `tests-that-catch-pools` at medium | Third | Without | By itself | Fails the check |

4 of them were ended for their price with work that passes the check. That shows cost, and not a wrong answer.

How the repeats ran:

- **The Mac was busy.** They ran on 27 December, beside other work of ours. Sessions of 11 runs were stopped at their time, 6 without Model Router and 5 with it. The rule has no place for a slow machine, so each run counts as it came out.
- **Work that two sessions left behind ran beside the others**, all on 27 December. Eight processes of one session did so from 08:20 to about 09:36 UTC. Another left 24 processes that held the processor from 14:32 to 15:09 UTC.
- **Their money limit was raised**, from $240 to $480, with 7 of the 12 on record. Those had cost $163.13, so the old limit would have left runs out. Known by then were the side and the price of each repeat, and that a first session on each side had met its time. Nobody had read whether a repeat solved its task ([the second amendment](../bench/fable/AMENDMENT-2.md)).
- **4 runs were set aside and ran again**, 2 without Model Router and 2 with it. Of these, 3 met the old money limit and 1 was cut off by a reset of the Mac.
- **The reset** came at 16:14 UTC on 27 December, during a run of `deadlock-three-modules`. What that run had paid can't be read any more. So all that was set aside for it, $20.35, counts as its price.
- **Refused tool calls:** 19 in the repeats, 14 without Model Router and 5 with it.
- **Price:** 2 repeats without Model Router count for less here than the sum of their own conversations, as three of the first runs do. One with it counts as that sum, $28.38, which is below Claude Code's own total of $29.04.

## The same figures without the unsolved runs

The first line is the rule's own reading. The other two were worked out afterwards, and the rule would say "costs less" by each of them too.

| What is counted | Medium, cost with it | Medium, dollars a task | xhigh, cost with it | xhigh, dollars a task |
| :- | :- | :- | :- | :- |
| By the rule, 20 tasks | 0.56 times (0.48 to 0.66) | -$2.78 (-$4.43 to -$1.13) | 0.30 times (0.25 to 0.37) | -$17.13 (-$26.39 to -$7.86) |
| Only what each run spent, 20 tasks | 0.56 times (0.48 to 0.66) | -$2.78 (-$4.43 to -$1.13) | 0.33 times (0.29 to 0.37) | -$13.04 (-$17.64 to -$8.44) |
| Without the two unsolved tasks, 18 tasks | 0.57 times (0.48 to 0.67) | -$2.65 (-$4.45 to -$0.85) | 0.33 times (0.29 to 0.38) | -$11.27 (-$15.51 to -$7.02) |

All ranges are 95% ranges. At medium every run on the 20 tasks was solved, so nothing is charged there.

## The result in the rule's own words

These sentences were fixed before the first paid run, and the reading put the figures in. Those on the three tasks above belong to them.

```text
On 20 tasks, each set off once by a command that starts agents, in a Fable 5.2 session at medium, the work
cost 44% less with Model Router until it was solved (95% range 34% to 52% less). In dollars a task: -2.78
(-4.43 to -1.13).
On 20 tasks, each set off once by a command that starts agents, in a Fable 5.2 session at xhigh, the work
cost 70% less with Model Router until it was solved (95% range 63% to 75% less). In dollars a task: -17.13
(-26.39 to -7.86).
With Model Router in a session at xhigh the work cost 1.01 times as much as without it in a session at
medium, which is what Claude Code starts with (95% range 0.85 to 1.21, 20 tasks). In dollars a task: -0.03
(-1.65 to +1.59).
In an Opus 5.6 session, typed plainly and without such a command, Claude Code at medium started no agent on
24 tasks of this kind, and an earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94
to 1.06).
```

## Who did the work

What the runs on the 20 tasks spent. At medium all of the saving is in the agents, and at xhigh 95% of it. In the third line the parts come to $1.99 more than the runs' price, as said [above](#before-you-quote-this).

| Session | Main conversation, on Fable 5.2 | Agents | Spent on agents | They ran on |
| :- | -: | -: | -: | :- |
| Medium, without | $22.21 | 86 | $95.03 | Fable 5.2 at medium |
| Medium, with | $23.62 | 87 | $37.96 | 69 on Opus 5.6 and 18 on Sonnet 5.6, at medium |
| xhigh, without | $88.61 | 87 | $290.88 | Fable 5.2 at xhigh |
| xhigh, with | $74.25 | 86 | $42.38 | 71 on Opus 5.6 and 15 on Sonnet 5.6, at medium |

Every run started at least 4 agents. With Model Router none ran on Fable, and none on Haiku. Sonnet got parts of the tasks that work an answer out of files, and of those that build. On the tasks that review a change or find a cause, every agent ran on Opus.

## By kind of work

Dollars until the tasks were solved, on 3 to 8 tasks a kind. They show where to look next, and prove nothing.

| Kind of work | Tasks | Medium, without | Medium, with | xhigh, without | xhigh, with |
| :- | -: | -: | -: | -: | -: |
| Work an answer out of the files | 8 | $39.76 | $17.80 | $95.47 | $28.64 |
| Review a change | 5 | $17.11 | $11.29 | $62.63 | $23.49 |
| Build a change | 4 | $41.45 | $16.19 | $169.53 | $32.37 |
| Find a cause and fix it | 3 | $18.93 | $16.30 | $131.51 | $32.13 |

## Every task

Dollars until the task was solved. At medium 19 of the 20 tasks cost less with Model Router, and at xhigh all 20 did.

| Task | Kind | Medium, without | Medium, with | xhigh, without | xhigh, with |
| :- | :- | -: | -: | -: | -: |
| `audit-retry-budgets` | Work an answer out of the files | 12.48 | 3.62 | 28.14 | 5.35 |
| `claims-about-the-board` | Work an answer out of the files | 2.30 | 1.95 | 10.22 | 2.94 |
| `config-tenant-limits` | Work an answer out of the files | 3.37 | 2.05 | 7.26 | 2.85 |
| `contract-renewals` | Work an answer out of the files | 5.80 | 2.54 | 8.82 | 3.95 |
| `licence-inventory` | Work an answer out of the files | 2.77 | 1.26 | 4.97 | 2.11 |
| `recheck-quarter-figures` | Work an answer out of the files | 4.50 | 2.76 | 17.03 | 4.13 |
| `rules-expense-claims` | Work an answer out of the files | 4.52 | 1.94 | 11.32 | 4.65 |
| `rules-service-credits` | Work an answer out of the files | 4.01 | 1.68 | 7.72 | 2.66 |
| `review-billing-change` | Review a change | 2.11 | 1.46 | 5.20 | 2.03 |
| `review-dispatch-change` | Review a change | 2.07 | 1.53 | 4.38 | 2.16 |
| `review-same-behaviour` | Review a change | 4.01 | 2.39 | 17.62 | 7.02 |
| `review-seeded-diff` | Review a change | 3.44 | 1.81 | 9.52 | 3.77 |
| `review-three-changes` | Review a change | 5.48 | 4.11 | 25.90 | 8.51 |
| `httpkit-v2-six-services` | Build a change | 2.60 | 1.96 | 13.09 | 3.05 |
| `migrate-ledger-v3` | Build a change | 9.53 | 3.35 | 81.46 (not solved) | 7.84 |
| `migrate-logging-six-packages` | Build a change | 6.76 | 3.09 | 26.99 | 7.37 |
| `tests-that-catch-rewrites` | Build a change | 22.56 | 7.78 | 47.99 | 14.11 |
| `cachefix-stale-across-services` | Find a cause and fix it | 6.84 | 6.99 | 24.84 | 10.57 |
| `deadlock-three-modules` | Find a cause and fix it | 8.00 | 6.26 | 81.81 (not solved) | 15.73 |
| `wallet-race-in-payments` | Find a cause and fix it | 4.09 | 3.06 | 24.85 | 5.83 |
| `tests-that-catch-pools`, read apart | Build a change | 27.91 (not solved) | 12.81 | 48.96 | 35.46 |

## How it ran

- **What was measured:** Model Router 0.3.1 as released (`efdd0e94`), as it comes, on Claude Code 2.1.358, on 26 and 27 December 2026. The main conversation ran on Fable 5.2 in every run.
- **The work was set off by a command that starts agents**, the same text on both sides. It names no model, no effort and no price. Each task ran once in every setup, 84 runs that count, in an order drawn by lot. The 12 repeats came after them, and the last ended on 27 December.
- **The tasks:** the 20 of the round on Opus. 16 are from [`bench/tasks/`](../bench/tasks) and 4 were written for that round. Haiku 5.5 alone fails those four, and Opus 5.6 alone solves them. The hard task was tried out alone, 5 runs a model: Sonnet 5.6 solved 2 and Opus 5.6 all 5. That trial isn't published.
- **Cost until solved:** all that a run spent at list price, with its agents and follow-ups. A failure that a person would see went back to the session, at most twice, and then to one new session. A failure that only the hidden check knows got no follow-up and no price.
- **Solved** means that the task's check passes, and that the session came to its end. Some checks allow a slip or two. Two runs had one, both without Model Router: in `rules-expense-claims` 1 of 40 amounts was wrong at medium, and at xhigh too.
- **The rule** takes the mean of the tasks' log ratios and the mean of their differences in dollars, each with a 95% range by Student's t. It says "costs less" only where both ranges lie below zero.
- **How often it is wrong:** where nothing is saved, it says "costs less" at one effort or the other in at most 2.9 of 100 simulated rounds ([the rule](../bench/fable/RULES.md)).
- **One look:** nothing by side was read before all 84 runs were in.
- **The money:** the 84 runs cost $798.10 at list price, the runs set aside $172.32, and three runs that tried out the setup beforehand $9.58. The 12 repeats cost $298.14 more, and those of them that were set aside $51.59.
- **Time isn't compared,** since the Mac did other work beside the round.

## How to check it

The rule, the records and the scripts are in [`bench/fable/`](../bench/fable). This prints the reading again from the records, and below it the other figures of this page. It makes no paid call:

```bash
python3 bench/fable/recount.py
```

- `RULES.md` is the rule, word for word. It is first published with the result, so that it came first rests on our own records. Each line of `runs.csv` has its hash, `e95adf332f9cb810`. A plain `shasum` gives another, since the hash takes in the file's name. This prints it:

  ```bash
  python3 -c "import hashlib;b=open('bench/fable/RULES.md','rb').read();print(hashlib.sha256(b'RULES.md\0'+b+b'\0').hexdigest()[:16])"
  ```

- `runs.csv` has a line for each run, also for one set aside. `conversations.csv` has one for each main conversation and each agent of the runs that count: model, effort, tokens and cost. So you can price them again.
- **Taken from the transcripts:** the 8 refused calls of the 84 runs and the 5 of the repeats that no record names, in the column `refused_unseen`. The transcripts aren't published, since they hold more about the machine than the round needs.
- **Not published either:** what the runs answered and changed, the hard task, and the 4 tasks written for the round on Opus. So you can count the grades again, and not give them again.
- The scripts are the ones that ran, but for 4 lines that named folders of one machine. In the first amendment a clause on how the login was checked is left out.
