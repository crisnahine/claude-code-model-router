<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_0.3.1_FABLE.md">Benchmark of 0.3.1 on Fable</a></p>
<!-- End of page head. -->

# Benchmark of 0.3.2

**With `session_routing` at `auto`, a task cost 22% less on average than on Opus 5.6 alone, and all 40 tasks together 14% less in dollars. 233 of 240 runs were solved, against 237. By the rule we had fixed first, that is a win over Opus alone. Plain Sonnet 5.6 cost less still, and solved 234.**

[`session_routing`](GUIDE.md#session-routing) is an option of Model Router, a prototype that is **off by default**. It chooses the model of your own conversation by the work you ask for. So we asked: somebody has Claude Code open on Opus 5.6 and types a request. Does the same work cost less with the option, and is it as good?

The round ran 40 everyday tasks in three kinds of session, 6 times each: Opus 5.6, the same with the option at `auto`, and Sonnet 5.6, since anybody can type `/model sonnet`. The requests have 73 to 180 words. Each points to pages in its repository that say what is right.

| Session | Cost of a task until solved | Against Opus 5.6 alone (95% range) | Solved (95% range) |
| :- | -: | :- | :- |
| Opus 5.6 | $0.77 | 1 | 237 of 240 (96.4% to 99.7%) |
| Opus 5.6 with Model Router | $0.66 | 0.78 times (0.71 to 0.86) | 233 of 240 (94.1% to 98.8%) |
| Sonnet 5.6 | $0.42 | 0.53 times (0.51 to 0.55) | 234 of 240 (94.6% to 99.1%) |

- **22% or 14%?** Both are right. For the 22% each task counts the same, by the geometric mean of the tasks' own ratios. The 14% adds up the dollars at list price, and the dearer tasks mostly stayed on Opus. The rule asks for a saving by both.
- **Solved** means that the task's check passes. The ranges are exact ones over the runs (Clopper-Pearson), and decide nothing. They are too narrow, for Model Router by about half, since its failures sit on a few tasks.

## Before you quote this

The figures in this section, by kind of task, on time and on the unsolved runs were worked out after the result was known. By themselves they prove nothing.

- **Plain Sonnet did better on both counts.** By the same rule it would have won against Opus too, and by more: 47% less a task, and at most 3.8 in 100 fewer solved. If Sonnet is good enough for all your work, `/model sonnet` is the cheaper choice.
- **The saving comes from 17 tasks that went to Sonnet every time.** They cost 0.57 times as much, and hold 97% of the dollars saved. The 17 that stayed on Opus every time cost 1.02 times as much, all reviews and larger faults among them. The other 6 came to 0.89 times. So what is saved depends on the mix of work, and we chose this one.
- **Sessions more than an hour apart save less.** Model Router changes the text of two tools, so its sessions can't use the start of the prompt that plain sessions mostly find in the cache. They write their own, 14,244 tokens, when none has used that model for an hour. That costs $0.11 on Opus 5.6 and $0.06 on Sonnet 5.6. Here as many as ten sessions ran at once, so only 3 of 240 paid it.
  - If every session wrote its own start, and plain ones still found 12,301 tokens, as they did after long pauses in earlier runs, a task would cost 0.89 times as much (95% range 0.81 to 0.98). That is $0.033 less (from $0.090 less to $0.024 more), and 0.96 times for all tasks together. By the rule that is no proven difference. A task that stays on Opus would cost 14% more than without Model Router.
  - If no session of any kind found anything in the cache, a task would cost 0.78 times as much (0.70 to 0.86).
- **Where only one of the two solved a task, it was Opus alone.** That was so in 4 of the 240 pairs of runs, with Model Router and without. Three are `csv-import-rules`, which went to Sonnet every time: 1 of 6 solved, against 4 of 6. Of the 114 runs that went to Sonnet 108 were solved, and 112 on Opus in the same rounds. The 17 tasks that always went there can't rule out 10.4 in 100 fewer, just over the 10 we allowed. Without `csv-import-rules` that is 5.7.
- **The tasks were too solvable to show that the choosing helps.** In 36 of the 40, every run on every side was solved. Of the 126 runs that stayed on Opus 125 were solved. Plain Sonnet solved 124 in the same rounds, at half the cost. The case for the option is work that Sonnet fails at, and this round had little of it.
- **What it is good for, as measured:** an Opus session with a mix of small and hard requests that you don't want to sort by hand.

## The result in the rule's own words

These sentences were fixed before the first paid run, and the reading put the figures in. "Won" means against Opus 5.6 alone.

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

This is what [the rule](../bench/everyday/RULES.md) asked. Each limit is a one-sided 97.5% limit over the tasks. A ratio is the cost with Model Router over the cost without it, and a difference is with it less without it.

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

There are two to seven tasks a kind, so this shows where to look next and no more. Each cell has the mean cost of a task until solved, and the solved runs.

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

The cost until solved, the solved runs, and the models that Model Router's conversation ran on, with the number of runs. No conversation moved from one to the other.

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

## What the unsolved runs got wrong

Nobody would have seen any of the 16. The files were there, the tests that came with the task passed, and each session reported its work as finished. The checks failed them, and a Claude model read why:

- **11 are in `csv-import-rules`.** 8 of them miss one line of its rules alone, on how an old postcode is written after a change of country, and that line can be read in two ways. Counted as solved, they would make it 239 on Opus, 236 with Model Router and 237 on Sonnet, and the verdict would stay.
- Two more of the 11, one with Model Router and one on Sonnet, refuse a whole file when a single row lacks its customer number. The last lists a row's problems in the wrong order.
- **The other 5:** one lost edit in each kind of session, one flag left out of a list with Model Router, and one fault missed in a review on Sonnet.

## A blind reading

After the result was known, ten Claude readers compared the answers. They got one run of each task and side, drawn by lot, without the sides' names. Each serious fault that they named was then checked by running the code.

| Of 40 answers each | Opus 5.6 | With Model Router | Sonnet 5.6 |
| :- | -: | -: | -: |
| Serious faults | 4 | 3 | 4 |
| To merge as it is | 36 | 37 | 29 |

- **In 23 of the 40, Model Router's session ran on Opus itself.** There the reading compares Opus with Opus.
- **In the 17 where it ran on Sonnet**, the readers put Opus alone first 3 times and Model Router never. In 14 they saw no difference. Model Router's answers had 3 serious faults there, and Opus's 1. That leans towards Opus, and is too little to prove anything.
- **Plain Sonnet** had fewer answers to merge as they are than Opus: 7 tasks against it and none for it. It is one of many comparisons.
- **What it can't show:** each side had solved 39 of these 40, so it says little about the runs that failed. The wording tells Opus from Sonnet in 39 of the 40 tasks, which can sway a reader.

## How it ran

- **What was measured:** a build made before the release of 0.3.2 ([`1c24e3d5`](https://github.com/crisnahine/claude-code-model-router/tree/1c24e3d5)), on Claude Code 2.1.358, on 26 December 2026. The plugin has changed since, in 21 files and its README, so what is released isn't quite what ran. In that build the option had `auto` as its only way to be on, and it did what `always` does now. The two files that sort a prompt and choose the conversation's model, both named `conversation.ts`, are the same.
- **The sorting text** was finished on the same evening as the tasks. It last changed minutes before the round was frozen, when the tasks were already written. It was tried on other prompts, none of these 40 among them, and other agents wrote the tasks. For that you have only our word.
- **Before the round** we expected about 20% less a task, from runs of older tasks. An earlier build of the option had one try-out, 48 runs on 24 of those, with nothing to compare it to. It isn't published.
- **The sessions:** the request was typed alone, with no word on models, agents or prices. No effort was set, so all ran at medium. The prompt cache was kept for an hour on every side, as on a subscription. With an API key Claude Code keeps it for [five minutes](https://code.claude.com/docs/en/prompt-caching#which-ttl-each-request-gets) unless you set it otherwise, so there a shorter pause is enough to save less.
- **The runs:** all 720 are in, 6 of each task and session, and none was set aside. They cost $419.38 at list price. A task ran once in every session, one after another, in an order drawn by lot. Every task had its first turn before any had its second.
- **Cost until solved** is all that a session spent, the plugin's own requests included. A failure that a person sees would have gone back to the session. None came up, so no run had a follow-up.
- **An unsolved run** is charged one more plain run of its task. With no charge the verdict stays. From a little over two plain runs for each, the rule would find no proven difference in cost.
- **Refused tool calls:** nobody was there to approve one. Claude Code refused 5 on Opus 5.6, 9 with Model Router and 2 on Sonnet 5.6.
- **One look:** nothing by side was read before the round was closed. The frozen reading stopped with an error after the table of tasks, at the count of refused tool calls. That count was mended for this page, and nothing before it changed.

## What this round doesn't show

- **Long conversations.** Each session had a single request. What [the guide](GUIDE.md#session-routing) says that long conversations save or cost comes from a simulation of ours, which isn't published. With one hard prompt in four it cost about 2% more there. Sonnet itself [stayed right late](LATE_ANSWERS.md) in two long conversations, in a test without the plugin.
- **Other sessions.** Nothing was measured in a session on another model or at another effort, on another machine, or with a `CLAUDE.md`.
- **Other work.** These tasks aren't drawn from anybody's own work. The rule's ranges allow for how much tasks like these differ, and not for another kind of work or another mix. A vague request without a written rule may be sorted in another way.
- **Time.** The Mac was under load, with other work beside the round. So this page gives no minutes, only a comparison. On average a session took 1.14 times as long with Model Router as on Opus alone (95% range 1.06 to 1.23), and 1.17 times on plain Sonnet (1.03 to 1.33).
- **What a person would say of the work.** Claude wrote the tasks, and scripts grade them. So "solved" means that the task's check passes. A check can miss a fault. [Ten Claude readers](#a-blind-reading) read one answer a task from each side, and no person did.
- **A bill.** Costs are Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way.
- **The rest of the plugin.** No session started an agent, on any side, and Model Router never chose Haiku. So this round says nothing about the plugin's main job, choosing models for agents. [The round of 0.3.1](BENCHMARK_0.3.1.md) had work that starts agents, without this option, and found no proven difference in cost.

## How to check it

The rule, the records, the scripts and the tasks are in [`bench/everyday/`](../bench/everyday). This prints the reading again from the records, and makes no paid call:

```bash
python3 bench/everyday/recount.py
```

- `RULES.md` is the rule, word for word. It was first published with the result, so that it came first rests on our own records. Each line of `runs.csv` has its hash, `10b97b68209d7437`. A plain `shasum` gives another, since the hash takes in the file's name. This prints it:

  ```bash
  python3 -c "import hashlib;b=open('bench/everyday/RULES.md','rb').read();print(hashlib.sha256(b'RULES.md\0'+b+b'\0').hexdigest()[:16])"
  ```

- `runs.csv` has a line for each run, with counts, costs, grades, seconds, start and order. It doesn't hold what each session found in the cache, so the figures on sessions far apart can't be checked from it. `sim.py` finds how often the rule is wrong.
- `tasks/` has each task's request, its files, a right answer and its check. Left out are the known right and wrong answers that prove each check, and what made the tasks' files: 6,246 files, 13 MB.
- The scripts are the ones that ran, but for 4 lines that named folders of one machine. In `csv-import-rules` the made-up addresses now end in `.example`, so that none can be somebody's.
- The transcripts aren't published, since they hold more about the machine than the round needs. [bench/README.md](../bench/README.md#the-everyday-round) says how to run the round again.
