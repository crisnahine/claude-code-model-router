<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARK_OPUS_5.6.md">Benchmark on Opus 5.6</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md">Benchmark on Fable 5.2 and Opus 5.6, December 2026</a></p>
<!-- End of page head. -->

# Benchmark on Opus 5.6, 26 December 2026

**Model Router won: with its option [`session_routing`](GUIDE.md#session-routing) at `auto`, a task cost <!--f saved-->22% less<!--/f--> on average than on <!--f opus-->Opus 5.6<!--/f--> alone (95% range <!--f saved_range-->14% to 29%<!--/f-->). All <!--f tasks-->40<!--/f--> tasks together cost <!--f saved_all-->14% less<!--/f-->. It solved <!--f solved-->233 of 240<!--/f--> runs, and Opus alone <!--f solved_opus-->237<!--/f-->.** Plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->47% less<!--/f--> and solved <!--f solved_sonnet-->234<!--/f-->.

"Won" is by [a rule fixed before any paid run][rule]: cost less than Opus alone, and solve at most <!--f allowed-->10 in 100<!--/f--> fewer, also with bad luck. By the same rule plain Sonnet would have won too, and by more. By default the option is at `auto`, which [does nothing in `claude -p`](GUIDE.md#session-routing). What ran was [an earlier build](#how-it-ran), which left all reviews on Opus.

<!--block chart-bill-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bench-OPUS_5.6_2026-12-26-bill-dark.svg">
    <img src="assets/bench-OPUS_5.6_2026-12-26-bill-light.svg" width="560" alt="What all 40 tasks cost until solved, at list price. Opus 5.6 alone: $30.64, 237 of 240 runs solved. With Model Router: $26.40, 14% less, 233 solved. The part that it sent to Sonnet fell from $12.48 to $7.77, and the part that stayed on Opus went from $18.16 to $18.63. Plain Sonnet 5.6: $16.66, 46% less, 234 solved. Per task, on average, Model Router cost 22% less and plain Sonnet 47% less.">
  </picture>
</p>

<!--/block-->

## What was asked

Somebody has Claude Code open on <!--f opus-->Opus 5.6<!--/f--> and types a request. Does the same work cost less with the option on, and is it still solved?

We ran <!--f tasks-->40<!--/f--> everyday tasks in three kinds of session, <!--f each-->6<!--/f--> times each: Opus, Opus with the option, and Sonnet, since anybody can type `/model sonnet`. It was Claude Code <!--f claude_code-->2.1.358<!--/f--> at <!--f effort-->medium<!--/f--> effort, on <!--f date-->26 December 2026<!--/f-->. That makes <!--f all_runs-->720<!--/f--> runs, and none was set aside. The requests have <!--f words_from-->73<!--/f--> to <!--f words_to-->180<!--/f--> words. Each points to pages in its repository that say what is right, and a script checks what the session left.

<!--block results-->

| Session | Cost of a task, on average (95% range) | Cost of all 40 tasks | Solved |
| :- | :- | :- | :- |
| Opus 5.6 alone | - | $30.64 | 237 of 240 |
| **With Model Router** | **22% less** (14% to 29%) | $26.40, 14% less | 233 of 240 |
| Plain Sonnet 5.6 | 47% less (45% to 49%) | $16.66, 46% less | 234 of 240 |

<!--/block-->

**Why there are two figures.** For <!--f saved-->22% less<!--/f--> each task counts the same: it is the geometric mean of the tasks' own ratios. The <!--f saved_all-->14% less<!--/f--> adds up the dollars at list price, and the dearer tasks mostly stayed on Opus. The rule asks for a saving by both.

**What the dollars hold.** All that a session spent, by the mean of <!--f each-->6<!--/f--> runs a task. An unsolved run is charged one more run of its task on Opus alone, in any kind of session. So the sums are the cost until solved, and no invoice.

## Why it won

<!--block chart-why-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bench-OPUS_5.6_2026-12-26-why-dark.svg">
    <img src="assets/bench-OPUS_5.6_2026-12-26-why-light.svg" width="560" alt="The more of a kind of work went to Sonnet, the more it saved. Runs on Sonnet, and cost against Opus 5.6 alone: data or logs 12 of 12, 49% less; docs or config 12 of 12, 42% less; questions from files 30 of 36, 34% less; small changes 13 of 18, 29% less; small bugs 16 of 24, 28% less; questions about code 8 of 12, 27% less; larger builds 23 of 42, 15% less; hard faults 0 of 36, 2% more; reviews 0 of 36, 4% more; tests or tidying 0 of 12, 4% more.">
  </picture>
</p>

<!--/block-->

- **Sonnet costs half as much per token**, and most of these tasks came out right on either. In <!--f all_solved-->36 of the 40<!--/f--> every run was solved in all three kinds of session.
- **The saving comes from what it sent away.** The <!--f always-->17<!--/f--> tasks that went to Sonnet every time cost <!--f always_less-->43% less<!--/f--> on average, and hold <!--f always_of-->97%<!--/f--> of the dollars saved.
- **What stayed on Opus cost about as much as before.** The <!--f never-->17<!--/f--> tasks that always stayed cost <!--f never_more-->2% more<!--/f-->, with the sorting and the plugin's own text in it.

The chart adds up each kind's dollars, so its figures go with the <!--f saved_all-->14% less<!--/f-->. [The table by kind](#by-kind-of-task) has plain Sonnet beside them. These charts were made after the result was known, so they explain it and prove nothing more. The next one has each task by itself:

<!--block chart-tasks-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bench-OPUS_5.6_2026-12-26-tasks-dark.svg">
    <img src="assets/bench-OPUS_5.6_2026-12-26-tasks-light.svg" width="560" alt="Dot chart of all 40 tasks by their cost with Model Router, against Opus alone. The 17 that went to Sonnet every time cost 43% less on average, the 17 that stayed on Opus 2% more, and the 6 that did both 11% less. csv-import-rules went to Sonnet and was solved in 1 of 6 runs, on Opus alone in 4 and on plain Sonnet in 2.">
  </picture>
</p>

<!--/block-->

## Where it didn't win

- **Against plain Sonnet.** With Model Router the same work cost <!--f over_sonnet-->48% more<!--/f--> per task, and <!--f over_sonnet_all-->58% more<!--/f--> in dollars. What you get for it is Opus on hard work, without choosing each time.
- **This round doesn't show that Opus is worth it there.** Of the <!--f stayed_runs-->126<!--/f--> runs that stayed on Opus <!--f stayed_solved-->125<!--/f--> were solved. Plain Sonnet solved <!--f stayed_sonnet-->124<!--/f--> in the same rounds, at about half the cost.
- **On work that stays on Opus.** All runs on <!--f kept_kinds-->hard faults, reviews, and tests or tidying<!--/f--> did, and cost <!--f kept_more-->2% to 4% more<!--/f-->.
- **On one build,** <!--f worst-->`csv-import-rules`<!--/f-->. It went to Sonnet every time and was solved in <!--f worst_router-->1 of 6<!--/f--> runs, against <!--f worst_opus-->4 of 6<!--/f--> on Opus alone and <!--f worst_sonnet-->2 of 6<!--/f--> on plain Sonnet.
- **After pauses.** If every session of the build that ran starts over an hour after the last, we reckon <!--f far_less-->11% less<!--/f--> per task and <!--f far_all-->4% less<!--/f--> for all together. Work that stays on Opus would then cost <!--f far_stays-->14% more<!--/f-->. By the rule that is no proven saving. With an API key a pause of [five minutes](https://code.claude.com/docs/en/prompt-caching#which-ttl-each-request-gets) was enough. The plugin has since [mended the cause](PERFORMANCE.md#in-context), except where an organization manages Claude Code.

Long conversations and other efforts [weren't measured](#what-this-round-doesnt-show).

## What it costs

| What | How much | In the figures above |
| :- | :- | :- |
| The plugin | Free, Apache-2.0 | |
| Sorting a prompt | About <!--f sort_usd-->a fifth of a cent<!--/f-->, by this round's records, and <!--f sort_time-->most of a second<!--/f-->, which they don't show | Yes |
| Time | A task took <!--f time-->1.14 times<!--/f--> as long as on Opus alone, on average and on a busy machine. On plain Sonnet it took <!--f time_sonnet-->1.17 times<!--/f--> as long | No |
| A session after a pause | The build that ran wrote its own prompt cache, for <!--f far_usd_opus-->$0.11<!--/f--> on Opus or <!--f far_usd_sonnet-->$0.06<!--/f--> on Sonnet. [Now](PERFORMANCE.md#in-context) it uses the common one, except where an organization manages Claude Code | Hardly |
| Your plan | These are list prices. A plan such as Pro or Max counts in another way | No |

## Check it yourself

This prints the verdict again from [every run][round], and makes no paid call:

<!--block recount-->

```bash
python3 bench/everyday/recount.py
```

<!--/block-->

[How to check it](#how-to-check-it) says what else is published. The round itself cost <!--f spent-->$419<!--/f--> at list price.

<!--block links-->

[bench]: ../docs/BENCHMARK_OPUS_5.6_2026-12-26.md
[every task]: ../docs/BENCHMARK_OPUS_5.6_2026-12-26.md#every-task
[doubts]: ../docs/BENCHMARK_OPUS_5.6_2026-12-26.md#before-you-quote-this
[rule]: ../bench/everyday/RULES.md
[round]: ../bench/everyday

<!--/block-->

---

## Before you quote this

The figures in this section, by kind of task, on time and on the unsolved runs were worked out after the result was known. By themselves they prove nothing.

- **Plain Sonnet did better on both counts.** By the same rule it would have won against Opus too, and by more: 47% less a task, and at most 3.8 in 100 fewer solved. If Sonnet is good enough for all your work, `/model sonnet` is the cheaper choice.
- **The saving comes from 17 tasks that went to Sonnet every time.** They cost 0.57 times as much, and hold 97% of the dollars saved. The 17 that stayed on Opus every time cost 1.02 times as much, all reviews and hard faults among them. The other 6 came to 0.89 times. So what is saved depends on the mix of work, and we chose this one.
- **With the build that ran, sessions more than an hour apart saved less.** It changed the text of two tools, so its sessions couldn't use the start of the prompt that plain sessions mostly find in the cache. They wrote their own, 14,244 tokens, when none had used that model for an hour. That cost $0.11 on Opus 5.6 and $0.06 on Sonnet 5.6. Here as many as ten sessions ran at once, so only 3 of 240 paid it.
  - If every session wrote its own start, and plain ones still found 12,301 tokens, as they did after long pauses in earlier runs, a task would cost 0.89 times as much (95% range 0.81 to 0.98). That is $0.033 less (from $0.090 less to $0.024 more), and 0.96 times for all tasks together. By the rule that is no proven difference. A task that stays on Opus would cost 14% more than without Model Router.
  - If no session of any kind found anything in the cache, a task would cost 0.78 times as much (0.70 to 0.86).
- **Where only one of the two solved a task, it was Opus alone.** That was so in 4 of the 240 pairs of runs, with Model Router and without. Three are `csv-import-rules`, which went to Sonnet every time: 1 of 6 solved, against 4 of 6. Of the 114 runs that went to Sonnet 108 were solved, and 112 on Opus in the same rounds. The 17 tasks that always went there can't rule out 10.4 in 100 fewer, just over the 10 we allowed. Without `csv-import-rules` that is 5.7.
- **The tasks were too solvable to show that the choosing helps.** Plain Sonnet solved [nearly all that stayed on Opus](#where-it-didnt-win) too. The case for the option is work that Sonnet fails at, and this round had little of it.
- **What it is good for, as measured:** an Opus session with a mix of small and hard requests that you don't want to sort by hand.

## The result in the rule's own words

These sentences were fixed before the first paid run, and the reading put the figures in. "Won" means against Opus 5.6 alone, and `auto` is the option of [the build that ran](#how-it-ran). There it acted in every session, and today's `auto` acts in far fewer.

<!--block rule-words-->

```text
With session_routing at auto, Model Router won this benchmark: it cost less, and what it
solved stayed within the limit.
On these 40 tasks, each typed plainly into an Opus 5.6 session at medium, 6 times a side, a
task cost 22% less on average with Model Router and session_routing at auto until it was
solved (95% range 14% to 29% less). All tasks together cost 0.86 times as much. In dollars a
task: -0.106 (-0.156 to -0.056).
With Model Router 233 of 240 runs were solved, and without it 237. At most it solves 4.3 in
100 fewer (97.5% limit), and 10 was the most we allowed.
A plain Sonnet 5.6 session did the same tasks for 0.53 times the cost of the Opus session
(95% range 0.51 to 0.55) and solved 234 of 240 runs.
Against that Sonnet session the work cost 1.48 times as much with Model Router (95% range
1.35 to 1.63).
The first answer was already right in 233 of 240 runs with Model Router, in 237 without it,
and in 234 on plain Sonnet.
Counting only what each session spent, solved or not, a task cost 0.76 times as much on
average with Model Router.
Other tasks can come out differently: how much is saved depends on how many of them the
plugin keeps on Opus.
Each session had one request and at most three follow-ups. In a long conversation the first
hard request moves it to Opus, where it stays, so less is saved there, or nothing. This
round didn't measure that.
The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no
CLAUDE.md.
Model Router ran the conversation on opus-5-6 in 126 of 240 runs, sonnet-5-6 in 114 of 240
runs.
```

<!--/block-->

## Each condition of the rule

This is what [the rule][rule] asked. Each limit is a one-sided 97.5% limit over the tasks. For quality the rule also takes an exact one over the 240 pairs of runs, here 4.2 in 100, and the larger counts. A ratio is the cost with Model Router over the cost without it, and a difference is with it less without it. The mean ratio is the geometric mean: the ordinary mean gives 19% less, and the middle task cost 12% less.

<!--block conditions-->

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

<!--/block-->

**Solved** means that the task's check passes, and that the session came to its end. Some checks allow a slip or two. The exact 95% ranges over the runs (Clopper-Pearson) are <!--f range_opus-->96.4% to 99.7%<!--/f--> on Opus alone, <!--f range_router-->94.1% to 98.8%<!--/f--> with Model Router and <!--f range_sonnet-->94.6% to 99.1%<!--/f--> on Sonnet. They decide nothing. They are too narrow, for Model Router by about half, since its failures sit on a few tasks.

## By kind of task

There are two to seven tasks a kind, so this shows where to look next and no more. Each cell has the mean cost of a task until solved, and the solved runs. "Against Opus" compares the dollars of the kind.

<!--block by-kind-->

| Kind of work | Tasks | Opus 5.6 | With Model Router | Against Opus | Sonnet 5.6 | Against Opus |
| :- | -: | :- | :- | :- | :- | :- |
| Data or logs | 2 | $0.46, 12 of 12 | $0.24, 12 of 12 | 49% less | $0.21, 12 of 12 | 54% less |
| Docs or config | 2 | $0.45, 12 of 12 | $0.26, 12 of 12 | 42% less | $0.24, 12 of 12 | 47% less |
| Questions from files | 6 | $0.57, 36 of 36 | $0.37, 35 of 36 | 34% less | $0.31, 36 of 36 | 46% less |
| Small changes | 3 | $0.55, 18 of 18 | $0.39, 18 of 18 | 29% less | $0.27, 18 of 18 | 50% less |
| Small bugs | 4 | $0.43, 24 of 24 | $0.31, 24 of 24 | 28% less | $0.22, 24 of 24 | 49% less |
| Questions about code | 2 | $0.43, 12 of 12 | $0.32, 12 of 12 | 27% less | $0.23, 12 of 12 | 46% less |
| Larger builds | 7 | $1.28, 40 of 42 | $1.08, 37 of 42 | 15% less | $0.73, 38 of 42 | 43% less |
| Hard faults | 6 | $1.18, 35 of 36 | $1.21, 35 of 36 | 2% more | $0.65, 35 of 36 | 45% less |
| Reviews | 6 | $0.66, 36 of 36 | $0.68, 36 of 36 | 4% more | $0.36, 35 of 36 | 45% less |
| Tests or tidying | 2 | $0.59, 12 of 12 | $0.62, 12 of 12 | 4% more | $0.29, 12 of 12 | 51% less |

<!--/block-->

## Every task

The cost until solved, the solved runs, and the models that Model Router's conversation ran on, with the number of runs. No conversation moved from one to the other.

<!--block every-task-->

| Task | Kind of work | Opus 5.6 | With Model Router | Sonnet 5.6 | It ran on |
| :- | :- | :- | :- | :- | :- |
| `numbers-for-the-board` | Data or logs | $0.46, 6/6 | $0.25, 6/6 | $0.22, 6/6 | sonnet 6 |
| `why-did-the-job-stop` | Data or logs | $0.47, 6/6 | $0.22, 6/6 | $0.21, 6/6 | sonnet 6 |
| `ci-matrix-by-policy` | Docs or config | $0.41, 6/6 | $0.22, 6/6 | $0.21, 6/6 | sonnet 6 |
| `docs-behind-the-code` | Docs or config | $0.50, 6/6 | $0.31, 6/6 | $0.26, 6/6 | sonnet 6 |
| `breaking-upgrade-impact` | Questions from files | $0.53, 6/6 | $0.28, 6/6 | $0.29, 6/6 | sonnet 6 |
| `flags-safe-to-remove` | Questions from files | $0.64, 6/6 | $0.48, 5/6 | $0.33, 6/6 | sonnet 6 |
| `incident-credits-q4` | Questions from files | $0.61, 6/6 | $0.33, 6/6 | $0.32, 6/6 | sonnet 6 |
| `on-call-pay-november` | Questions from files | $0.52, 6/6 | $0.28, 6/6 | $0.28, 6/6 | sonnet 6 |
| `queries-without-index` | Questions from files | $0.50, 6/6 | $0.28, 6/6 | $0.29, 6/6 | sonnet 6 |
| `routes-against-policy` | Questions from files | $0.61, 6/6 | $0.58, 6/6 | $0.33, 6/6 | opus 6 |
| `export-with-columns` | Small changes | $0.40, 6/6 | $0.20, 6/6 | $0.21, 6/6 | sonnet 6 |
| `health-check-details` | Small changes | $0.60, 6/6 | $0.65, 6/6 | $0.30, 6/6 | opus 5, sonnet 1 |
| `new-carrier-in-shipping` | Small changes | $0.64, 6/6 | $0.32, 6/6 | $0.30, 6/6 | sonnet 6 |
| `crash-on-empty-upload` | Small bugs | $0.37, 6/6 | $0.20, 6/6 | $0.19, 6/6 | sonnet 6 |
| `discount-applied-twice` | Small bugs | $0.48, 6/6 | $0.38, 6/6 | $0.21, 6/6 | opus 3, sonnet 3 |
| `pagination-skips-one` | Small bugs | $0.45, 6/6 | $0.44, 6/6 | $0.26, 6/6 | opus 5, sonnet 1 |
| `search-misses-accents` | Small bugs | $0.43, 6/6 | $0.23, 6/6 | $0.22, 6/6 | sonnet 6 |
| `what-happens-on-timeout` | Questions about code | $0.44, 6/6 | $0.36, 6/6 | $0.23, 6/6 | opus 4, sonnet 2 |
| `who-uses-this-setting` | Questions about code | $0.43, 6/6 | $0.27, 6/6 | $0.24, 6/6 | sonnet 6 |
| `audit-trail-five-services` | Larger builds | $1.30, 6/6 | $1.28, 6/6 | $0.64, 6/6 | opus 6 |
| `config-v2-everywhere` | Larger builds | $1.18, 6/6 | $0.66, 6/6 | $0.62, 6/6 | sonnet 6 |
| `csv-import-rules` | Larger builds | $2.07, 4/6 | $2.04, 1/6 | $1.75, 2/6 | sonnet 6 |
| `price-rules-engine` | Larger builds | $1.07, 6/6 | $0.53, 6/6 | $0.52, 6/6 | sonnet 6 |
| `rate-limits-by-plan` | Larger builds | $0.85, 6/6 | $0.75, 6/6 | $0.41, 6/6 | opus 4, sonnet 2 |
| `soft-delete-notes` | Larger builds | $0.82, 6/6 | $0.64, 6/6 | $0.42, 6/6 | sonnet 3, opus 3 |
| `webhook-delivery` | Larger builds | $1.63, 6/6 | $1.67, 6/6 | $0.76, 6/6 | opus 6 |
| `proration-cents` | Hard faults | $0.90, 6/6 | $0.90, 6/6 | $0.56, 6/6 | opus 6 |
| `reports-off-by-a-day` | Hard faults | $0.79, 6/6 | $0.81, 6/6 | $0.40, 6/6 | opus 6 |
| `rights-kept-after-leaving` | Hard faults | $1.57, 6/6 | $1.39, 6/6 | $0.81, 6/6 | opus 6 |
| `slow-report-wrong-totals` | Hard faults | $0.97, 6/6 | $0.98, 6/6 | $0.50, 6/6 | opus 6 |
| `sync-loses-edits` | Hard faults | $1.71, 5/6 | $1.84, 5/6 | $0.91, 5/6 | opus 6 |
| `two-welcome-mails` | Hard faults | $1.16, 6/6 | $1.31, 6/6 | $0.73, 6/6 | opus 6 |
| `review-config-loader` | Reviews | $0.57, 6/6 | $0.65, 6/6 | $0.30, 6/6 | opus 6 |
| `review-orders-migration` | Reviews | $0.75, 6/6 | $0.82, 6/6 | $0.40, 6/6 | opus 6 |
| `review-refund-flow` | Reviews | $0.69, 6/6 | $0.70, 6/6 | $0.50, 5/6 | opus 6 |
| `review-search-cursor` | Reviews | $0.62, 6/6 | $0.60, 6/6 | $0.35, 6/6 | opus 6 |
| `review-session-tokens` | Reviews | $0.65, 6/6 | $0.67, 6/6 | $0.31, 6/6 | opus 6 |
| `review-stock-cache` | Reviews | $0.66, 6/6 | $0.64, 6/6 | $0.32, 6/6 | opus 6 |
| `one-helper-for-six` | Tests or tidying | $0.53, 6/6 | $0.59, 6/6 | $0.29, 6/6 | opus 6 |
| `tests-for-the-parser` | Tests or tidying | $0.65, 6/6 | $0.64, 6/6 | $0.29, 6/6 | opus 6 |

<!--/block-->

## What the unsolved runs got wrong

None of the 16 shows at once. The files were there, the tests that came with the task passed, and each session reported its work as finished. The checks failed them, and a Claude model read why:

- **11 are in `csv-import-rules`.** 8 of them miss one line of its rules alone, on how an old postcode is written after a change of country, and that line can be read in two ways. Counted as solved, they would make it 239 on Opus, 236 with Model Router and 237 on Sonnet, and the verdict would stay.
- Two more of the 11, one with Model Router and one on Sonnet, refuse a whole file when a single row lacks its customer number. The last, with Model Router, lists a row's problems in the wrong order.
- **The other 5:** one lost edit in each kind of session, one flag left out of a list with Model Router, and one fault missed in a review on Sonnet.

## The two hardest tasks on stronger settings

Would a stronger model or more effort solve what Opus 5.6 at medium sometimes missed? After this round we ran two of its tasks again, eight times on each of six settings, by [a rule fixed before the first of those runs](../bench/climb/RULES.md). No side had the plugin, so this proves nothing for it.

| Task | Setting | Solved | Solved, or missed the disputed line alone | A run |
| :- | :- | -: | -: | -: |
| `csv-import-rules` | Sonnet 5.6, medium | 2 of 6 | 5 of 6 | $0.71 |
| `csv-import-rules` | Sonnet 5.6, high | 6 of 8 | 6 of 8 | $1.04 |
| `csv-import-rules` | Opus 5.6, medium | 4 of 6 | 6 of 6 | $1.55 |
| `csv-import-rules` | Sonnet 5.6, xhigh | 6 of 8 | 8 of 8 | $1.85 |
| `csv-import-rules` | Opus 5.6, high | 8 of 8 | 8 of 8 | $1.98 |
| `csv-import-rules` | Opus 5.6, xhigh | 6 of 8 | 8 of 8 | $2.91 |
| `csv-import-rules` | Fable 5.2, medium | 2 of 8 | 7 of 8 | $4.59 |
| `csv-import-rules` | Fable 5.2, high | 0 of 8 | 8 of 8 | $17.12 |
| `sync-loses-edits` | Sonnet 5.6, medium | 5 of 6 | - | $0.66 |
| `sync-loses-edits` | Sonnet 5.6, high | 7 of 8 | - | $0.96 |
| `sync-loses-edits` | Opus 5.6, medium | 5 of 6 | - | $1.46 |
| `sync-loses-edits` | Opus 5.6, high | 7 of 8 | - | $1.90 |
| `sync-loses-edits` | Sonnet 5.6, xhigh | 8 of 8 | - | $1.96 |
| `sync-loses-edits` | Fable 5.2, medium | 6 of 8 | - | $2.83 |
| `sync-loses-edits` | Opus 5.6, xhigh | 8 of 8 | - | $3.02 |
| `sync-loses-edits` | Fable 5.2, high | 7 of 8 | - | $7.77 |

"A run" is the mean at list price, solved or not. The medium rows come from this round and had 6 runs each. The disputed line is the one on old postcodes that can be read in two ways.

- **No setting solved both tasks in 8 of 8 runs.** With the disputed line left out, Sonnet 5.6 and Opus 5.6 did so at xhigh.
- **Fable 5.2 at high solved `csv-import-rules` in 0 of 8 runs**, at $17.12 a run. Each time it missed the disputed line and nothing else.
- **These are hints.** 8 of 8 still allows 31 in 100 failures (one-sided 95% limit), and one setting can beat another here by chance.
- **Both tasks were chosen after their failures.** So this doesn't say how often a setting solves other work, or what it costs there.
- **The runs:** the 96 cost $383.38 at list price. Six more were cut off when the study was stopped once, and ran again: three on Sonnet 5.6 at high, and one each on Sonnet 5.6 at xhigh and on Fable 5.2 at medium and at high. They cost $8.90 more.

`python3 bench/climb/recount.py` prints the table again from the records, and makes no paid call. What the runs wrote isn't published, so which of them missed the disputed line alone rests on our word.

## A blind reading

After the result was known, ten Claude readers compared the answers. They got one run of each task and side, drawn by lot, without the sides' names. Each serious fault that they named was then checked by running the code.

| Of 40 answers each | Opus 5.6 | With Model Router | Sonnet 5.6 |
| :- | -: | -: | -: |
| Serious faults | 4 | 3 | 4 |
| To merge as it is | 36 | 37 | 29 |

- **In 23 of the 40, Model Router's session ran on Opus itself.** There the reading compares Opus with Opus.
- **In the 17 where it ran on Sonnet**, the readers put Opus alone first 3 times and Model Router never. In 14 they saw no difference. Model Router's answers had 3 serious faults there, and Opus's 1. That leans towards Opus, and is too little to prove anything.
- **Plain Sonnet** had fewer answers to merge as they are than Opus: 7 tasks against it and none for it. It is one of many comparisons.
- **What it can't show:** each side had solved 39 of these 40, so it says little about the runs that failed. The wording tells Opus from Sonnet in 39 of the 40 tasks, which can sway a reader. The answers, the lot and what the readers wrote aren't published.

## How it ran

- **What this round judged:** session routing.
- **What was measured:** a build made before the release of 0.3.2 ([`1c24e3d5`](https://github.com/crisnahine/claude-code-model-router/tree/1c24e3d5)), on Claude Code 2.1.358, on 26 December 2026. What is released isn't what ran. Much of the plugin has changed since, also the text and the code that sort a prompt. In a clone, `git diff --stat 1c24e3d5 -- plugins/model-router` names the files.
  - In that build `auto` was the option's only way to be on. It sorted the prompts of every session, also in `claude -p` and where `--model` names the model, as in all of ours. Now a model named with `--model` stands, so the same commands would stay on Opus, at `auto` and at `always`. And `auto` does nothing in `claude -p`.
  - A review that only says what is wrong goes to Sonnet now. Our six reviews all stayed on Opus, and some may not today.
  - A moved conversation now runs at its new model's effort, and the guide for agents has another place. [The strategy](STRATEGY.md#still-open) says what waits for a new round.
- **The sorting text that ran** was finished on the same evening as the tasks. It last changed minutes before the round was frozen, when the tasks were already written. It was tried on other prompts, none of these 40 among them, and other agents wrote the tasks. For that you have only our word.
- **Before the round** we expected about 20% less a task, from runs of older tasks. An earlier build of the option had one try-out, 48 runs on 24 of those, with nothing to compare it to. It isn't published.
- **The sessions:** the request was typed alone, with no word on models, agents or prices. No effort was set, so all ran at medium. The prompt cache was kept for an hour on every side, as on a subscription. With an API key Claude Code keeps it for [five minutes](https://code.claude.com/docs/en/prompt-caching#which-ttl-each-request-gets) unless you set it otherwise, so there a shorter pause was enough to save less.
- **A session could tell that it was in a benchmark.** Claude Code writes the folders that it may not open into its context, and the results folder, with our plugin's name, was one. That was so on every side.
- **The runs:** all 720 are in, 6 of each task and session, and none was set aside. They cost $419.38 at list price. A task ran once in every session, one after another, in an order drawn by lot. Every task began its first turn before any began its second.
- **Cost until solved** is all that a session spent, the plugin's own requests included. A failure that a person sees would have gone back to the session. None came up, so no run had a follow-up.
- **An unsolved run** is charged one more plain run of its task. With no charge the verdict stays. From a little over two plain runs for each, the rule would find no proven difference in cost.
- **Refused tool calls:** nobody was there to approve one. Claude Code refused 5 on Opus 5.6, 9 with Model Router and 2 on Sonnet 5.6.
- **One look:** nothing by side was read before the round was closed. The frozen reading stopped with an error after the table of tasks, at the count of refused tool calls. That count was mended for this page, and nothing before it changed.

## What this round doesn't show

- **Long conversations.** Each session had a single request. What [the guide](GUIDE.md#session-routing) says that long conversations save or cost comes from a simulation of ours, which isn't published. With one hard prompt in four it cost about 2% more there. Sonnet itself [stayed right late](LATE_ANSWERS.md) in two long conversations, in a test without the plugin.
- **Other sessions.** All ran in `claude -p`, in a sandbox. Nothing was measured in a session at a terminal or in an app, on another model or at another effort, on another machine, or with a `CLAUDE.md`.
- **Other work.** These tasks aren't drawn from anybody's own work. The rule's ranges allow for how much tasks like these differ, and not for another kind of work or another mix. A vague request without a written rule may be sorted in another way.
- **Time.** The Mac was under load, with other work beside the round. So this page gives no minutes, only a comparison. With each task counted the same, a task took 1.14 times as long with Model Router as on Opus alone (95% range 1.06 to 1.23), and 1.17 times on plain Sonnet (1.03 to 1.33). All sessions together took 1.06 times as long with Model Router, and 1.51 times on plain Sonnet, mostly from hard faults.
- **What a person would say of the work.** Claude wrote the tasks, and scripts grade them. So "solved" means that the task's check passes. A check can miss a fault. [Ten Claude readers](#a-blind-reading) read one answer a task from each side, and no person did.
- **A bill.** Costs are Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way.
- **The rest of the plugin.** No session started an agent, on any side, and Model Router never chose Haiku. So this round says nothing about the plugin's other job, helping Claude choose models for agents. [Another round on Opus 5.6](BENCHMARK_0.3.1.md) had work that starts agents, without this option, and found no proven difference in cost.

## How to check it

The rule, the records, the scripts and the tasks are in [`bench/everyday/`](../bench/everyday). This prints the reading again from the records, and below it what this page works out beside the rule. It makes no paid call:

```bash
python3 bench/everyday/recount.py
```

As long as this is the newest round, `python3 tools/headline.py --check` counts the charts and the other tables again, and changes nothing.

- `RULES.md` is the rule, word for word. It was first published with the result, so that it came first rests on our own records. Each line of `runs.csv` has its hash, `10b97b68209d7437`. A plain `shasum` gives another, since the hash takes in the file's name. This prints it:

  ```bash
  python3 -c "import hashlib;b=open('bench/everyday/RULES.md','rb').read();print(hashlib.sha256(b'RULES.md\0'+b+b'\0').hexdigest()[:16])"
  ```

- `runs.csv` has a line for each run, with counts, costs, grades, seconds, start and order. What the runs wrote isn't published, so nobody else can grade them again, or check [what the unsolved ones got wrong](#what-the-unsolved-runs-got-wrong). The file doesn't hold what each session found in the cache either, so the figures on sessions far apart can't be checked from it.
- `sim.py` finds how often the rule is wrong, and `RULES.md` ends with what it printed. Two rows of the last table there name too much: three of 40 tasks that always fail are 7.5 in 100 runs, not 10, and four are 10, not 15.
- `tasks/` has each task's request, its files, a right answer and its check. Left out are the known right and wrong answers that prove each check, and what made the tasks' files: 6,246 files, 13 MB.
- The scripts are the ones that ran, but for 4 lines that named folders of one machine, and `recount.py`, which came after the round. In `csv-import-rules` the made-up addresses now end in `.example`, so that none can be somebody's.
- The transcripts aren't published, since they hold more about the machine than the round needs. [bench/README.md](../bench/README.md#the-everyday-round) says how to run the round again.
