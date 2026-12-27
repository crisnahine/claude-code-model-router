<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARK_0.3.1_FABLE.md">Benchmark of 0.3.1 on Fable</a> &nbsp;&middot;&nbsp; Next: <a href="LATE_ANSWERS.md">Late answers</a></p>
<!-- End of page head. -->

# Benchmark of 0.3.1

**We found no proven difference in cost, at medium or at xhigh effort.** With Model Router one task at xhigh wasn't solved in its first run. Without it every task was.

**The repeats don't show which side is better.** One side alone solved that task, so the rule had it run twice more on each side at xhigh, and all four of these runs solved it. That makes 1 of 3 runs not solved with Model Router, and 0 of 3 without it.

| Session | Without Model Router | With Model Router | Cost with it, against without | Verdict |
| :- | -: | -: | :- | :- |
| Opus 5.6 at medium | $47.93, 21 of 21 solved | $45.30, 21 of 21 solved | 0.94 times (95% range 0.83 to 1.05) | No proven difference |
| Opus 5.6 at xhigh | $83.82, 21 of 21 solved | $93.53, 20 of 21 solved | 0.80 times (95% range 0.67 to 0.95) | No proven difference |

The dollars are for the 20 tasks that the verdict rests on, until each was solved. The 21st is a very hard one and is read apart. The ratio gives each task the same weight.

- **Why xhigh has no verdict.** The rule asks for two things: a lower cost for each task on average, and fewer dollars for all of them together. At xhigh the first holds and the second doesn't. 17 of the 20 tasks cost less with Model Router, but the one it didn't solve cost $39.45 against $15.73. In dollars a task: +$0.49 (95% range -$2.14 to +$3.11).
- **At medium** 12 of the 20 tasks cost less with it, and 8 more. In dollars a task: -$0.13 (95% range -$0.38 to +$0.12).
- **A higher effort cost more than the router took off, but that isn't proven.** Claude Code starts at medium. With Model Router in a session at xhigh the work cost 1.29 times as much as without it in a session at medium (95% range 1.02 to 1.63, 20 tasks). In dollars a task: +$2.28 (95% range -$1.24 to +$5.80).
- **Where Claude starts no agent, there is nothing to route.** Typed plainly, without [the command that this round used](#how-it-ran), Claude Code at medium started no agent on 24 tasks of this kind. An earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94 to 1.06, not published).

[The same round in a Fable 5.2 session](BENCHMARK_0.3.1_FABLE.md) came later and has a page of its own.

## The task that wasn't solved

`tests-that-catch-rewrites` asks for tests that catch every wrong rewrite of a small module. With Model Router at xhigh the session ran into its 60 minutes, went on, and was stopped a few cents past its price limit, $23.63. What it left passes the task's check, but the session never said it was done, and the rule counts that as not solved. It is charged what it spent and one more run without the plugin. Without Model Router the same task ran into its 60 minutes too, and was done after a follow-up.

The four repeats cost $11.70 and $14.14 with Model Router, and $13.38 and $15.33 without it. They count for the question of quality alone, as the rule says, so the costs above stay as they were.

## By kind of work

These sums were looked at after the result was known, on 3 to 8 tasks a kind. They show where to look next, and prove nothing.

| Kind of work | Tasks | Medium, without | Medium, with | xhigh, without | xhigh, with |
| :- | -: | -: | -: | -: | -: |
| Work an answer out of the files | 8 | $16.12 | $12.40 | $22.60 | $15.75 |
| Review a change | 5 | $8.54 | $9.83 | $13.10 | $11.28 |
| Build a change | 4 | $14.54 | $12.91 | $29.75 | $47.85 |
| Find a cause and fix it | 3 | $8.74 | $10.16 | $18.38 | $18.64 |

Of the agents, Model Router's sessions gave 29 of 90 at medium and 25 of 91 at xhigh to Sonnet 5.6, most of them to work an answer out or to check one. The rest ran on Opus 5.6, and none on Haiku. In a session at xhigh its Opus agents ran at high effort, which is what `agent_effort` does as shipped. Without the plugin every agent ran on Opus 5.6 at the session's effort.

## Every task

Dollars until the task was solved.

| Task | Kind | Medium, without | Medium, with | xhigh, without | xhigh, with |
| :- | :- | -: | -: | -: | -: |
| `audit-retry-budgets` | Work an answer out of the files | 3.53 | 2.38 | 5.30 | 2.61 |
| `claims-about-the-board` | Work an answer out of the files | 1.17 | 1.09 | 1.74 | 2.05 |
| `config-tenant-limits` | Work an answer out of the files | 1.53 | 1.22 | 2.17 | 1.53 |
| `contract-renewals` | Work an answer out of the files | 2.74 | 2.28 | 3.31 | 2.60 |
| `licence-inventory` | Work an answer out of the files | 1.25 | 0.85 | 1.56 | 0.96 |
| `recheck-quarter-figures` | Work an answer out of the files | 2.17 | 1.94 | 3.31 | 2.72 |
| `rules-expense-claims` | Work an answer out of the files | 2.05 | 1.51 | 3.13 | 1.99 |
| `rules-service-credits` | Work an answer out of the files | 1.68 | 1.13 | 2.08 | 1.30 |
| `review-billing-change` | Review a change | 1.11 | 1.77 | 1.53 | 1.28 |
| `review-dispatch-change` | Review a change | 1.17 | 1.32 | 1.55 | 1.47 |
| `review-same-behaviour` | Review a change | 1.62 | 1.95 | 2.93 | 2.46 |
| `review-seeded-diff` | Review a change | 1.55 | 1.72 | 2.66 | 2.45 |
| `review-three-changes` | Review a change | 3.08 | 3.05 | 4.42 | 3.62 |
| `httpkit-v2-six-services` | Build a change | 1.84 | 1.59 | 3.92 | 2.42 |
| `migrate-ledger-v3` | Build a change | 3.45 | 2.23 | 4.68 | 2.90 |
| `migrate-logging-six-packages` | Build a change | 3.11 | 2.73 | 5.41 | 3.08 |
| `tests-that-catch-rewrites` | Build a change | 6.14 | 6.36 | 15.73 | 39.45 (not solved) |
| `cachefix-stale-across-services` | Find a cause and fix it | 2.15 | 2.77 | 5.11 | 3.22 |
| `deadlock-three-modules` | Find a cause and fix it | 4.22 | 4.23 | 8.41 | 11.90 |
| `wallet-race-in-payments` | Find a cause and fix it | 2.37 | 3.17 | 4.86 | 3.52 |
| `security-tar-symlink-chain`, read apart | Find a cause and fix it | 6.49 | 5.48 | 17.75 | 7.39 |

## How it ran

- **What was measured:** Model Router 0.3.1 as released (`efdd0e94`), as it comes, on Claude Code 2.1.358, on 26 December 2026. Every session ran on Opus 5.6.
- **The work was set off by a command that starts agents**, the same text on both sides. It names no model and no effort. Each task ran once in every setup, 84 runs in all, in an order drawn by lot. The 4 repeats came after them.
- **The tasks:** 17 from [`bench/tasks/`](../bench/tasks), the one read apart among them, and 4 written for this round, which Haiku 5.5 alone fails and Opus 5.6 alone solves.
- **Cost until solved:** everything a session spent at list price, with its agents and follow-ups. A failure that a person would see went back to the session, at most twice, and then to one new session. A run that ended unsolved is charged one more run without the plugin.
- **Solved** means that a script checks what the run left and finds nothing wrong, and that the session came to its end.
- **The rule was fixed before the first paid run.** For each effort it takes the mean of the tasks' log ratios and the mean of their differences in dollars, each with a 95% range by Student's t. Less or more is said only where both ranges lie on one side. Nothing by side was read before all 84 runs were in.

## What to keep in mind

- One run a task and setup is little. A difference of a few percent can't be seen this way. Had the plugin truly cost 20% less, this rule would have said so in 20 to 70 of 100 simulated rounds, depending on how much the runs spread and how many aren't solved at once.
- Every task was set off so that agents start. How often your sessions start agents decides how much the router can change at all.
- No run was thrown out. In the 84 runs Claude Code turned down 11 tool calls, since nobody was there to approve them: 6 without Model Router and 5 with it.
- In the hard task one agent with Model Router was stopped by a safeguard of Anthropic's for security work, after Claude Code had moved it to Opus 4.8. The task was solved all the same.
- The Mac did other work at times, so the runs' minutes aren't compared. A slow Mac can bring a session nearer to its time limit, on either side.
- The runs' rows and transcripts aren't in the repository, and neither are this round's scripts and its 4 new tasks. [BENCHMARKS.md](BENCHMARKS.md) describes the bench that is.

