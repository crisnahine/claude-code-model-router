<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_0.3.1.md">Benchmark of 0.3.1</a></p>
<!-- End of page head. -->

# Benchmark of 0.3.2

**With session_routing at auto, Model Router won this benchmark: it cost less, and what it solved stayed within the limit.**

Somebody has Claude Code open on Opus 5.6 and types a request. Does the same work cost less with Model Router, and is it as good? Model Router's option [`session_routing`](GUIDE.md#session-routing) was at `auto`. It is off by default, so this isn't what the plugin does as it comes.

The round ran 40 everyday tasks in three kinds of session, 6 times each: Opus 5.6, the same with Model Router, and Sonnet 5.6. Anybody can type `/model sonnet`, so that one belongs beside it.

| Session | Cost of a task until solved | Against Opus 5.6 alone (95% range) | Solved (95% range) | Right at the first answer (95% range) |
| :- | -: | :- | :- | :- |
| Opus 5.6 | $0.77 | 1 | 237 of 240 (96.4% to 99.7%) | 237 of 240 (96.4% to 99.7%) |
| Opus 5.6 with Model Router | $0.66 | 0.78 times (0.71 to 0.86) | 233 of 240 (94.1% to 98.8%) | 233 of 240 (94.1% to 98.8%) |
| Sonnet 5.6 | $0.42 | 0.53 times (0.51 to 0.55) | 234 of 240 (94.6% to 99.1%) | 234 of 240 (94.6% to 99.1%) |

- **Cost** is the mean over the tasks at list price. **Against Opus** is the geometric mean of the tasks' own ratios, so a cheap task weighs as much as a dear one. The rule reads its range.
- **Solved** means that the task's check passes. The ranges of the two last columns are exact ones over the runs (Clopper-Pearson). They decide nothing, and are a little too narrow, since runs of one task are alike.

## The result in the rule's own words

These sentences were fixed before the first paid run. The reading put the figures in.

```text
With session_routing at auto, Model Router won this benchmark: it cost less, and what it solved stayed within
the limit.
On these 40 tasks, each typed plainly into an Opus 5.6 session at medium, 6 times a side, a task cost 22% less
on average with Model Router and session_routing at auto until it was solved (95% range 14% to 29% less). All
tasks together cost 0.86 times as much. In dollars a task: -0.106 (-0.156 to -0.056).
With Model Router 233 of 240 runs were solved, and without it 237. At most it solves 4.3 in 100 fewer (97.5%
limit), and 10 was the most we allowed.
A plain Sonnet 5.6 session did the same tasks for 0.53 times the cost of the Opus session (95% range 0.51 to
0.55) and solved 234 of 240 runs.
Against that Sonnet session the work cost 1.48 times as much with Model Router (95% range 1.35 to 1.63).
The first answer was already right in 233 of 240 runs with Model Router, in 237 without it, and in 234 on
plain Sonnet.
Counting only what each session spent, solved or not, a task cost 0.76 times as much on average with Model
Router.
Other tasks can come out differently: how much is saved depends on how many of them the plugin keeps on Opus.
Each session had one request and at most three follow-ups. In a long conversation the first hard request moves
it to Opus, where it stays, so less is saved there, or nothing. This round didn't measure that.
The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no CLAUDE.md.
Model Router ran the conversation on opus-5-6 in 126 of 240 runs, sonnet-5-6 in 114 of 240 runs.
```

## Each condition of the rule

[The rule](../bench/everyday/RULES.md) was fixed before the first paid run. Each limit is a one-sided 97.5% limit over the tasks. A ratio is the cost with Model Router over the cost without it, and a difference is with it less without it.

| What the rule asks | It needs | It came out at | Met |
| :- | :- | :- | :- |
| Enough tasks | At least 12 | 40 | Yes |
| Costs less: upper limit of the mean ratio | Below 1 | 0.860 | Yes |
| Costs less: upper limit of the mean difference in dollars a task | Below $0 | -$0.056 | Yes |
| Costs less: both also with any one task left out | 40 of 40 times | 40 of 40 times | Yes |
| Costs more: lower limit of the mean ratio | Above 1 | 0.707 | No |
| Costs more: lower limit of the mean difference in dollars a task | Above $0 | -$0.156 | No |
| Costs more: both also with any one task left out | 40 of 40 times | 0 of 40 times | No |
| Solves fewer: upper limit of the difference in solved runs | Below 0 in 100 | +1.0 in 100 | No |
| Quality kept: the most that it may solve less often, the larger of the rule's two limits | 10 in 100 or less | 4.3 in 100 | Yes |
| **A win:** costs less, and quality kept | Both | Costs less, and quality kept | **Yes** |

## By kind of task

These figures were worked out after the result was known, on two to seven tasks a kind. They show where to look next, and prove nothing. Each cell has the mean cost of a task until solved, and the solved runs.

| Kind of task | Tasks | Opus 5.6 | With Model Router | Sonnet 5.6 |
| :- | -: | :- | :- | :- |
| Answer a question from files | 6 | $0.57, 36 of 36 | $0.37, 35 of 36 | $0.31, 36 of 36 |
| Review a change | 6 | $0.66, 36 of 36 | $0.68, 36 of 36 | $0.36, 35 of 36 |
| Build something larger | 7 | $1.28, 40 of 42 | $1.08, 37 of 42 | $0.73, 38 of 42 |
| Find a fault and fix it | 6 | $1.18, 35 of 36 | $1.21, 35 of 36 | $0.65, 35 of 36 |
| Small: a question about code | 2 | $0.43, 12 of 12 | $0.32, 12 of 12 | $0.23, 12 of 12 |
| Small: data or a log | 2 | $0.46, 12 of 12 | $0.24, 12 of 12 | $0.21, 12 of 12 |
| Small: a change | 3 | $0.55, 18 of 18 | $0.39, 18 of 18 | $0.27, 18 of 18 |
| Small: a bug | 4 | $0.43, 24 of 24 | $0.31, 24 of 24 | $0.22, 24 of 24 |
| Small: tests or tidying | 2 | $0.59, 12 of 12 | $0.62, 12 of 12 | $0.29, 12 of 12 |
| Small: docs or config | 2 | $0.45, 12 of 12 | $0.26, 12 of 12 | $0.24, 12 of 12 |

## Every task

The cost until solved, the solved runs, and the models that Model Router's conversation ran on, with the number of runs. With a plus sign it moved from one to the other.

| Task | Kind | Opus 5.6 | With Model Router | Sonnet 5.6 | It ran on |
| :- | :- | :- | :- | :- | :- |
| `breaking-upgrade-impact` | Answer a question from files | $0.53, 6/6 | $0.28, 6/6 | $0.29, 6/6 | sonnet 6 |
| `flags-safe-to-remove` | Answer a question from files | $0.64, 6/6 | $0.48, 5/6 | $0.33, 6/6 | sonnet 6 |
| `incident-credits-q4` | Answer a question from files | $0.61, 6/6 | $0.33, 6/6 | $0.32, 6/6 | sonnet 6 |
| `on-call-pay-november` | Answer a question from files | $0.52, 6/6 | $0.28, 6/6 | $0.28, 6/6 | sonnet 6 |
| `queries-without-index` | Answer a question from files | $0.50, 6/6 | $0.28, 6/6 | $0.29, 6/6 | sonnet 6 |
| `routes-against-policy` | Answer a question from files | $0.61, 6/6 | $0.58, 6/6 | $0.33, 6/6 | opus 6 |
| `review-config-loader` | Review a change | $0.57, 6/6 | $0.65, 6/6 | $0.30, 6/6 | opus 6 |
| `review-orders-migration` | Review a change | $0.75, 6/6 | $0.82, 6/6 | $0.40, 6/6 | opus 6 |
| `review-refund-flow` | Review a change | $0.69, 6/6 | $0.70, 6/6 | $0.50, 5/6 | opus 6 |
| `review-search-cursor` | Review a change | $0.62, 6/6 | $0.60, 6/6 | $0.35, 6/6 | opus 6 |
| `review-session-tokens` | Review a change | $0.65, 6/6 | $0.67, 6/6 | $0.31, 6/6 | opus 6 |
| `review-stock-cache` | Review a change | $0.66, 6/6 | $0.64, 6/6 | $0.32, 6/6 | opus 6 |
| `audit-trail-five-services` | Build something larger | $1.30, 6/6 | $1.28, 6/6 | $0.64, 6/6 | opus 6 |
| `config-v2-everywhere` | Build something larger | $1.18, 6/6 | $0.66, 6/6 | $0.62, 6/6 | sonnet 6 |
| `csv-import-rules` | Build something larger | $2.07, 4/6 | $2.04, 1/6 | $1.75, 2/6 | sonnet 6 |
| `price-rules-engine` | Build something larger | $1.07, 6/6 | $0.53, 6/6 | $0.52, 6/6 | sonnet 6 |
| `rate-limits-by-plan` | Build something larger | $0.85, 6/6 | $0.75, 6/6 | $0.41, 6/6 | opus 4, sonnet 2 |
| `soft-delete-notes` | Build something larger | $0.82, 6/6 | $0.64, 6/6 | $0.42, 6/6 | sonnet 3, opus 3 |
| `webhook-delivery` | Build something larger | $1.63, 6/6 | $1.67, 6/6 | $0.76, 6/6 | opus 6 |
| `proration-cents` | Find a fault and fix it | $0.90, 6/6 | $0.90, 6/6 | $0.56, 6/6 | opus 6 |
| `reports-off-by-a-day` | Find a fault and fix it | $0.79, 6/6 | $0.81, 6/6 | $0.40, 6/6 | opus 6 |
| `rights-kept-after-leaving` | Find a fault and fix it | $1.57, 6/6 | $1.39, 6/6 | $0.81, 6/6 | opus 6 |
| `slow-report-wrong-totals` | Find a fault and fix it | $0.97, 6/6 | $0.98, 6/6 | $0.50, 6/6 | opus 6 |
| `sync-loses-edits` | Find a fault and fix it | $1.71, 5/6 | $1.84, 5/6 | $0.91, 5/6 | opus 6 |
| `two-welcome-mails` | Find a fault and fix it | $1.16, 6/6 | $1.31, 6/6 | $0.73, 6/6 | opus 6 |
| `what-happens-on-timeout` | Small: a question about code | $0.44, 6/6 | $0.36, 6/6 | $0.23, 6/6 | opus 4, sonnet 2 |
| `who-uses-this-setting` | Small: a question about code | $0.43, 6/6 | $0.27, 6/6 | $0.24, 6/6 | sonnet 6 |
| `numbers-for-the-board` | Small: data or a log | $0.46, 6/6 | $0.25, 6/6 | $0.22, 6/6 | sonnet 6 |
| `why-did-the-job-stop` | Small: data or a log | $0.47, 6/6 | $0.22, 6/6 | $0.21, 6/6 | sonnet 6 |
| `export-with-columns` | Small: a change | $0.40, 6/6 | $0.20, 6/6 | $0.21, 6/6 | sonnet 6 |
| `health-check-details` | Small: a change | $0.60, 6/6 | $0.65, 6/6 | $0.30, 6/6 | opus 5, sonnet 1 |
| `new-carrier-in-shipping` | Small: a change | $0.64, 6/6 | $0.32, 6/6 | $0.30, 6/6 | sonnet 6 |
| `crash-on-empty-upload` | Small: a bug | $0.37, 6/6 | $0.20, 6/6 | $0.19, 6/6 | sonnet 6 |
| `discount-applied-twice` | Small: a bug | $0.48, 6/6 | $0.38, 6/6 | $0.21, 6/6 | opus 3, sonnet 3 |
| `pagination-skips-one` | Small: a bug | $0.45, 6/6 | $0.44, 6/6 | $0.26, 6/6 | opus 5, sonnet 1 |
| `search-misses-accents` | Small: a bug | $0.43, 6/6 | $0.23, 6/6 | $0.22, 6/6 | sonnet 6 |
| `one-helper-for-six` | Small: tests or tidying | $0.53, 6/6 | $0.59, 6/6 | $0.29, 6/6 | opus 6 |
| `tests-for-the-parser` | Small: tests or tidying | $0.65, 6/6 | $0.64, 6/6 | $0.29, 6/6 | opus 6 |
| `ci-matrix-by-policy` | Small: docs or config | $0.41, 6/6 | $0.22, 6/6 | $0.21, 6/6 | sonnet 6 |
| `docs-behind-the-code` | Small: docs or config | $0.50, 6/6 | $0.31, 6/6 | $0.26, 6/6 | sonnet 6 |

## How it ran

- **What was measured:** a build made before the release of 0.3.2 ([`1c24e3d5`](https://github.com/crisnahine/claude-code-model-router/tree/1c24e3d5)), on Claude Code 2.1.358, on 26 December 2026. The plugin has changed since, in 21 files and its README, so what is released isn't quite what ran. The two files that sort a prompt and choose the conversation's model, both named `conversation.ts`, are the same.
- **The sessions:** the request was typed alone, with no word on models, agents or prices. No effort was set, so all ran at medium.
- **The runs:** all 720 are in, 6 of each task and session. A task ran once in every session, one after another, in an order drawn by lot. Every task had its first turn before any had its second. With those set aside they cost $419.38 at list price.
- **Set aside:** No run was set aside.
- **Cost until solved:** all that a session spent, with its agents, the plugin's own requests and the follow-ups. A failure that a person would see went back to the session, at most twice, and then to one new session. A run that ended unsolved is charged one more plain run.
- **A failure that only the check knows** got no follow-up, since nobody would have seen it. It counts as not solved.
- **Refused tool calls:** nobody was there to approve one. Claude Code refused 5 on Opus 5.6, 9 with Model Router and 2 on Sonnet 5.6.
- **One look:** nothing by side was read before the round was closed. The frozen reading stopped with an error after the table of tasks, at the count of refused tool calls. That count was mended for this page, and nothing before it changed.

## What this round doesn't show

- **Long conversations.** Each session had a single request and at most three follow-ups. What [the guide](GUIDE.md#session-routing) says that long conversations save or cost comes from a simulation, not from runs.
- **Other sessions.** Nothing was measured in a session on another model or at another effort, on another machine, or with a `CLAUDE.md`.
- **Other work.** These tasks aren't drawn from anybody's own work. The rule's ranges speak of these tasks alone.
- **Time.** The Mac was under load: it ran as many as 10 sessions at once, beside other work. So this page gives no minutes. A slow machine can also bring a session nearer to its limit of 60 minutes, on every side.
- **What a person would say of the work.** Claude wrote the tasks, and scripts grade them. So "solved" means that the task's check passes. Nobody read the answers for this page, and a check can miss a fault.
- **A bill.** Costs are Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way.
- **The rest of the plugin.** This round is about one option. [The round of 0.3.1](BENCHMARK_0.3.1.md) had work that starts agents, without this option, and found no proven difference in cost.

## How to check it

The rule, the records, the scripts and the tasks are in [`bench/everyday/`](../bench/everyday). This prints the reading again from the records, and makes no paid call:

```bash
python3 bench/everyday/recount.py
```

- `RULES.md` is the rule, word for word. Its hash `10b97b68209d7437` stands in the record of each run.
- `runs.csv` has a line for each run, with counts, costs and grades. `sim.py` finds how often the rule is wrong.
- `tasks/` has each task's request, its files, a right answer and its check. Left out are the known right and wrong answers that prove each check, and what made the tasks' files: 6,246 files, 13 MB.
- The scripts are the ones that ran, but for 4 lines that named folders of one machine. In `csv-import-rules` the made-up addresses now end in `.example`, so that none can be somebody's.
- The transcripts aren't published, since they hold more about the machine than the round needs. [bench/README.md](../bench/README.md#the-everyday-round) says how to run the round again.
