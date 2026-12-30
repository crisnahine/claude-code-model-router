<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARK_SETTINGS_2026-12.md">Benchmark of the settings</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_OPUS_5.6_2026-12-26.md">Benchmark on Opus 5.6, 26 December 2026</a></p>
<!-- End of page head. -->

# Benchmark on Opus 5.6

**Model Router won.** Its option [`session_routing`](GUIDE.md#session-routing) stood at <!--f setting-->`always`<!--/f-->. A task cost **<!--f saved-->25% less<!--/f-->** on average, against <!--f opus-->Opus 5.6<!--/f--> alone (95% range <!--f saved_range-->18% to 31%<!--/f-->). All <!--f tasks-->48<!--/f--> tasks together cost <!--f saved_all-->16% less<!--/f-->. It solved **<!--f solved-->184 of 192<!--/f-->** runs, and Opus alone <!--f solved_opus-->184<!--/f-->. Plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->44% less<!--/f--> and solved <!--f solved_sonnet-->181<!--/f-->.

"Won" is by [a rule fixed before any paid run][rule], which [stood on GitHub](https://github.com/crisnahine/claude-code-model-router/pull/55#issuecomment-8121496116) before the first one began. It asks that Model Router costs less than Opus alone, on the average task and in dollars. And it may solve at most <!--f allowed-->10 in 100<!--/f--> fewer, also with bad luck. By default the option is at `auto`, which [does nothing in `claude -p`](GUIDE.md#session-routing). <!--f ran-->The measured build sorted prompts as this version does. `auto` sorts the same way where it acts.<!--/f-->

<!--block chart-bill-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bench-OPUS_5.6-bill-dark.svg">
    <img src="assets/bench-OPUS_5.6-bill-light.svg" width="560" alt="What all 48 tasks cost until solved, at list price. Opus 5.6 alone: $32.03, 184 of 192 runs solved. With Model Router: $26.89, 16% less, 184 solved. The part that it sent to Sonnet fell from $13.02 to $7.84, and the part that stayed on Opus went from $19.01 to $19.05. Plain Sonnet 5.6: $18.77, 41% less, 181 solved. Per task, on average, Model Router cost 25% less and plain Sonnet 44% less.">
  </picture>
</p>

<!--/block-->

## What it means

- **For a mix of requests in an Opus session, the option saved money here.** What it solved stayed within the limit that was set before: <!--f router_apart-->as many runs<!--/f--> (95% range <!--f router_apart_range-->2.9 in 100 fewer to 2.9 in 100 more<!--/f-->).
- **If Sonnet is good enough for all your work, use it alone.** Against plain Sonnet the work cost <!--f over_sonnet-->34% more<!--/f--> per task with Model Router, and <!--f over_sonnet_all-->43% more<!--/f--> in dollars. It solved <!--f router_to_sonnet_apart-->1.6 runs in 100 more<!--/f--> (95% range <!--f router_to_sonnet_apart_range-->1.9 in 100 fewer to 5.1 in 100 more<!--/f-->). By the range neither solved provably more, so this round doesn't show that Opus is needed for the hard ones. By the same rule plain Sonnet would have won against Opus too, at a lower price.
- **It is no forecast of your bill.** What you save depends on your mix of work, and we chose this one.

## What it doesn't show

- **Long conversations.** Each run was one request to `claude -p`, in a sandbox. We haven't measured long ones with the plugin.
- **Other sessions.** The option ran at <!--f setting-->`always`<!--/f-->, since `auto` does nothing in `claude -p`. Other models, other efforts and sessions at a terminal weren't measured.
- **The plugin's other job,** helping Claude choose models for agents. [Other rounds](BENCHMARKS.md) had work that starts agents.

[Read this before you quote it](#before-you-quote-this).

## What was asked

Somebody has Claude Code open on <!--f opus-->Opus 5.6<!--/f--> and types a request. Does the same work cost less with the option on, and is it still solved?

We ran <!--f tasks-->48<!--/f--> new tasks in three kinds of session, <!--f each-->4<!--/f--> times each: Opus, Opus with the option, and Sonnet, since anybody can type `/model sonnet`. It was Claude Code <!--f claude_code-->2.1.358<!--/f--> at <!--f effort-->medium<!--/f--> effort, on <!--f date-->27 December 2026<!--/f-->. The requests have <!--f words_from-->84<!--/f--> to <!--f words_to-->220<!--/f--> words, and nearly all name the pages in their repository that say what is right. A script checks what the session left.

<!--block results-->

| Session | Cost of a task, on average (95% range) | Cost of all 48 tasks | Solved |
| :- | :- | :- | :- |
| Opus 5.6 alone | - | $32.03 | 184 of 192 |
| **With Model Router** | **25% less** (18% to 31%) | $26.89, 16% less | 184 of 192 |
| Plain Sonnet 5.6 | 44% less (41% to 47%) | $18.77, 41% less | 181 of 192 |

<!--/block-->

**Why there are two figures.** For the first one, <!--f saved-->25% less<!--/f-->, each task counts the same: it is the geometric mean of the tasks' own ratios. The second, <!--f saved_all-->16% less<!--/f-->, adds up the dollars at list price, where a dear task counts for more. The rule asks for a saving by both.

**What the dollars hold.** All that a session spent, by the mean of a task's runs. An unsolved run is charged one more run of its task on Opus alone, in any kind of session. So the sums are the cost until solved, and no invoice.

## Why it won

How much of each kind of work left Opus, and what the kind cost:

<!--block chart-why-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bench-OPUS_5.6-why-dark.svg">
    <img src="assets/bench-OPUS_5.6-why-light.svg" width="560" alt="Runs on Sonnet, and cost against Opus 5.6 alone: answers from files 40 of 44, 38% less; changes and tests 20 of 36, 20% less; builds 22 of 36, 14% less; reviews 8 of 24, 9% less; faults to find 16 of 52, 7% less.">
  </picture>
</p>

<!--/block-->

- **Sonnet costs half as much per token**, by Anthropic's [list prices](../bench/prices.json).
- **What it sent away cost less.** The <!--f always-->21<!--/f--> tasks that left Opus every time cost <!--f always_less-->45% less<!--/f--> on average. Of the <!--f gone_runs-->106<!--/f--> runs that left Opus <!--f gone_solved-->104<!--/f--> were solved. Opus alone solved <!--f gone_opus-->105<!--/f--> in the same rounds.
- **It saves nothing on work that stays on Opus.** In the benchmark the <!--f never-->18<!--/f--> tasks that always stayed there cost <!--f never_more-->1% more<!--/f--> on average.
- **The other <!--f some-->9<!--/f--> went either way,** and cost <!--f some_less-->14% less<!--/f--> on average.
- **Most of these tasks came out right on either.** In <!--f all_solved-->42 of the 48<!--/f--> every run was solved in all three kinds of session.

The chart adds up each kind's dollars, so its figures go with the second figure above. [The table by kind](#by-kind-of-task) has plain Sonnet beside them. These charts were made after the result was known, so they explain it and prove nothing more. The next one has each task by itself:

<!--block chart-tasks-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bench-OPUS_5.6-tasks-dark.svg">
    <img src="assets/bench-OPUS_5.6-tasks-light.svg" width="560" alt="Dot chart of all 48 tasks by their cost with Model Router, against Opus alone. The 21 that went to Sonnet every time cost 45% less on average, the 18 that stayed on Opus 1% more, and the 9 that did both 14% less.">
  </picture>
</p>

<!--/block-->

## What it costs

| What | How much | In the figures above |
| :- | :- | :- |
| The plugin | Free, Apache-2.0 | |
| Sorting a prompt | About <!--f sort_usd-->a quarter of a cent<!--/f--> and <!--f sort_time-->most of a second<!--/f--> | The dollars, yes |
| Time | A task took <!--f time-->1.09 times<!--/f--> as long as on Opus alone, on average. On plain Sonnet it took <!--f time_sonnet-->1.22 times<!--/f--> as long | No |
| Your plan | These are list prices. A plan such as Pro or Max counts in another way | No |

## Check it yourself

This prints the verdict again from [every run][round], and makes no paid call:

<!--block recount-->

```bash
python3 bench/always/recount.py
```

<!--/block-->

<!--block links-->

[bench]: ../docs/BENCHMARK_OPUS_5.6.md
[every task]: ../docs/BENCHMARK_OPUS_5.6.md#every-task
[doubts]: ../docs/BENCHMARK_OPUS_5.6.md#before-you-quote-this
[rule]: ../bench/always/RULES.md
[round]: ../bench/always

<!--/block-->

---

## Before you quote this

The figures in this section, by kind of task and on the unsolved runs were worked out after the result was known. By themselves they prove nothing.

- **In dollars a task.** A task's mean difference in dollars until solved is -$0.107 with Model Router (95% range -$0.153 to -$0.061), and -$0.276 on plain Sonnet (-$0.332 to -$0.221).
- **Other ways to average give other figures.** The first figure is a geometric mean: the ordinary mean gives 21% less, and the middle task cost 25% less. An unsolved run is charged one more run on Opus alone. Without that charge a task cost 0.75 times as much (95% range 0.69 to 0.82) with Model Router.
- **What each part cost.** The 21 tasks that left Opus every time cost 0.55 times as much on average. The 18 tasks that stayed on Opus every time cost 1.01 times as much on average. The 9 tasks that did both cost 0.86 times as much on average.
- **Who solved what.** In 3 of the 192 pairs of runs Opus alone solved the task and Model Router didn't, and in 3 it was the other way round. On the 18 tasks that always stayed on Opus, Model Router solved 67 of 72 runs, Opus alone 65 and plain Sonnet 63.
- **The ranges beside the solved runs are too narrow.** The exact 95% ranges over the runs are 92.0% to 98.2% on Opus 5.6 alone, 92.0% to 98.2% with Model Router and 90.0% to 97.1% on plain Sonnet 5.6. They take each run for a trial of its own, and the runs of one task are alike. They decide nothing.
- **Opus 5.6 at `low` effort didn't run.** Less effort on the same model is another way to spend less, and [Anthropic advises to compare the two](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence). Here Opus ran at `medium` alone, so this round can't say which of them costs less.
- **The rule can miss failures that sit on a few tasks.** Say the plugin solved 10 in 100 fewer, all of them on one task in ten. The rule would still say "solves as often" in about 8 of 100 rounds, and not in the 2.5 that its limit is made for. We counted that [before the round](../bench/always/RULES.md#how-often-the-rule-is-wrong).

## The result in the rule's own words

These sentences were fixed before the first paid run, and the reading put the figures in. There `router` is Model Router with the option at <!--f setting-->`always`<!--/f-->, `opus-medium` is Opus alone and `sonnet-medium` is plain Sonnet. "SHOWN" means that each part of the claim holds.

<!--block rule-words-->

```text
SHOWN: router against opus-medium: solves as often, costs less.
Model Router won this benchmark.
router against opus-medium: a task cost 0.75 times as much until it was solved (95% range
0.69 to 0.82), and all tasks together 0.84 times. The difference in what was solved is +0.0
in 100 (95% range -2.9 to +2.9).
router against sonnet-medium: a task cost 1.34 times as much until it was solved (95% range
1.23 to 1.46), and all tasks together 1.43 times. The difference in what was solved is +1.6
in 100 (95% range -1.9 to +5.1).
Each range is a 95% range by itself. Among many of them some are wrong by chance.
The range beside a side's solved runs counts each run as a trial of its own. The runs of one
task are alike, so that range is too narrow, and no claim goes by it.
All of it speaks of these tasks. Other tasks can come out differently.
The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no
CLAUDE.md.
```

<!--/block-->

## Each condition of the rule

This is what [the rule][rule] asked. Each limit is a one-sided 97.5% limit over the tasks. For the solved runs the rule also takes an exact one over the pairs of runs, and the wider counts. A ratio is the cost with Model Router over the cost without it, and a difference is with it less without it.

<!--block conditions-->

| What the rule asks | It needs | It came out at | Met |
| :- | :- | :- | :- |
| Enough tasks | At least 44 | 48 | Yes |
| Costs less: upper limit of the mean ratio | Below 1 | 0.825 | Yes |
| Costs less: upper limit of the mean difference in dollars a task | Below $0 | -$0.061 | Yes |
| Costs less: both also with any one task left out | 48 of 48 times | 48 of 48 times | Yes |
| Solves fewer: upper limit of the difference in solved runs | Below 0 in 100 | +2.9 in 100 | No |
| Quality kept: the most that it may solve less often, the larger of the rule's two limits | 10 in 100 or less | 2.9 in 100 | Yes |
| **A win:** costs less, and quality kept | Both | Costs less, and quality kept | **Yes** |

<!--/block-->

**Solved** means that the task's check passes, and that the person saw nothing wrong.

## By kind of task

There are 6 to 13 tasks a kind, so this shows where to look next and no more. Each cell has the mean cost of a task until solved, and the solved runs. "Against Opus" compares the dollars of the kind.

<!--block by-kind-->

| Kind of work | Tasks | Opus 5.6 | With Model Router | Against Opus | Sonnet 5.6 | Against Opus |
| :- | -: | :- | :- | :- | :- | :- |
| Answers from files | 11 | $0.37, 44 of 44 | $0.23, 43 of 44 | 38% less | $0.21, 43 of 44 | 42% less |
| Changes and tests | 9 | $0.85, 33 of 36 | $0.68, 35 of 36 | 20% less | $0.54, 31 of 36 | 36% less |
| Builds | 9 | $0.99, 32 of 36 | $0.85, 31 of 36 | 14% less | $0.55, 32 of 36 | 44% less |
| Reviews | 6 | $0.47, 24 of 24 | $0.42, 24 of 24 | 9% less | $0.28, 24 of 24 | 40% less |
| Faults to find | 13 | $0.66, 51 of 52 | $0.62, 51 of 52 | 7% less | $0.38, 51 of 52 | 43% less |

<!--/block-->

## Every task

The cost until solved, the solved runs, and the models that Model Router's conversation ran on, with the number of runs.

<!--block every-task-->

| Task | Kind of work | Opus 5.6 | With Model Router | Sonnet 5.6 | It ran on |
| :- | :- | :- | :- | :- | :- |
| `creatinine-reagent-recall` | Answers from files | $0.44, 4/4 | $0.29, 4/4 | $0.25, 4/4 | sonnet 3, opus 1 |
| `files-that-open-in-january` | Answers from files | $0.62, 4/4 | $0.32, 4/4 | $0.31, 4/4 | sonnet 4 |
| `organic-cover-before-the-audit` | Answers from files | $0.36, 4/4 | $0.20, 4/4 | $0.20, 4/4 | sonnet 4 |
| `park-deliveries-october` | Answers from files | $0.44, 4/4 | $0.30, 4/4 | $0.29, 4/4 | sonnet 4 |
| `scripts-for-a-third-examiner` | Answers from files | $0.24, 4/4 | $0.10, 4/4 | $0.10, 4/4 | sonnet 4 |
| `seats-behind-the-new-stage` | Answers from files | $0.36, 4/4 | $0.20, 4/4 | $0.23, 4/4 | sonnet 4 |
| `statuses-that-lead-to-a-refund` | Answers from files | $0.21, 4/4 | $0.22, 3/4 | $0.20, 3/4 | sonnet 3, opus 1 |
| `wagons-that-cannot-go` | Answers from files | $0.56, 4/4 | $0.31, 4/4 | $0.29, 4/4 | sonnet 4 |
| `what-a-late-return-sets-off` | Answers from files | $0.21, 4/4 | $0.11, 4/4 | $0.10, 4/4 | sonnet 4 |
| `what-rings-at-night` | Answers from files | $0.31, 4/4 | $0.29, 4/4 | $0.21, 4/4 | opus 2, sonnet 2 |
| `which-tyre-punctures-most` | Answers from files | $0.26, 4/4 | $0.17, 4/4 | $0.15, 4/4 | sonnet 4 |
| `commands-to-the-dock-stations` | Changes and tests | $0.77, 4/4 | $0.78, 4/4 | $0.45, 4/4 | opus 4 |
| `last-ski-bus-marked` | Changes and tests | $0.27, 4/4 | $0.19, 4/4 | $0.16, 4/4 | sonnet 4 |
| `seat-runs-on-the-door-list` | Changes and tests | $0.30, 4/4 | $0.16, 4/4 | $0.15, 4/4 | sonnet 4 |
| `substitute-values-for-gaps` | Changes and tests | $0.81, 4/4 | $0.43, 4/4 | $0.36, 4/4 | sonnet 4 |
| `tests-for-the-quota-book` | Changes and tests | $1.21, 4/4 | $1.21, 4/4 | $1.44, 1/4 | opus 4 |
| `tests-for-the-shore-outbox` | Changes and tests | $2.24, 1/4 | $1.65, 3/4 | $1.35, 2/4 | opus 4 |
| `tests-for-the-silence-alarm` | Changes and tests | $0.94, 4/4 | $1.06, 4/4 | $0.38, 4/4 | opus 4 |
| `trays-on-packing-list` | Changes and tests | $0.28, 4/4 | $0.17, 4/4 | $0.16, 4/4 | sonnet 4 |
| `van-stops-in-the-loan-desk` | Changes and tests | $0.86, 4/4 | $0.48, 4/4 | $0.46, 4/4 | sonnet 4 |
| `a-lane-for-each-buoy` | Builds | $2.48, 0/4 | $2.57, 0/4 | $1.78, 0/4 | opus 4 |
| `a-turn-at-the-hoists` | Builds | $0.84, 4/4 | $0.85, 4/4 | $0.38, 4/4 | opus 4 |
| `encoder-pool-under-licence` | Builds | $1.23, 4/4 | $1.26, 4/4 | $0.65, 4/4 | opus 4 |
| `hanging-plan-for-the-season` | Builds | $0.75, 4/4 | $0.37, 4/4 | $0.33, 4/4 | sonnet 4 |
| `labels-from-recipes` | Builds | $1.00, 4/4 | $1.18, 3/4 | $0.48, 4/4 | opus 1, sonnet 3 |
| `lift-opening-board` | Builds | $0.78, 4/4 | $0.46, 4/4 | $0.42, 4/4 | sonnet 4 |
| `missed-connections` | Builds | $0.55, 4/4 | $0.28, 4/4 | $0.30, 4/4 | sonnet 4 |
| `recorder-plans-for-winter` | Builds | $0.36, 4/4 | $0.27, 4/4 | $0.21, 4/4 | sonnet 3, opus 1 |
| `ward-cassettes` | Builds | $0.89, 4/4 | $0.43, 4/4 | $0.41, 4/4 | sonnet 4 |
| `review-auto-release` | Reviews | $0.46, 4/4 | $0.41, 4/4 | $0.26, 4/4 | opus 3, sonnet 1 |
| `review-lots-by-expiry` | Reviews | $0.41, 4/4 | $0.41, 4/4 | $0.24, 4/4 | opus 4 |
| `review-night-checks-of-scans` | Reviews | $0.50, 4/4 | $0.56, 4/4 | $0.30, 4/4 | opus 4 |
| `review-nightly-reorder` | Reviews | $0.54, 4/4 | $0.36, 4/4 | $0.35, 4/4 | sonnet 4 |
| `review-returns-queue` | Reviews | $0.46, 4/4 | $0.34, 4/4 | $0.28, 4/4 | sonnet 3, opus 1 |
| `review-shared-grid-limits` | Reviews | $0.43, 4/4 | $0.44, 4/4 | $0.23, 4/4 | opus 4 |
| `attendance-certificates-too-low` | Faults to find | $0.51, 4/4 | $0.43, 4/4 | $0.30, 4/4 | sonnet 2, opus 2 |
| `grips-overdue-unlisted` | Faults to find | $0.71, 4/4 | $0.73, 4/4 | $0.37, 4/4 | opus 4 |
| `hours-short-in-the-bulletin` | Faults to find | $0.67, 4/4 | $0.68, 4/4 | $0.39, 4/4 | opus 4 |
| `last-answers-not-saved` | Faults to find | $0.66, 4/4 | $0.67, 4/4 | $0.39, 4/4 | opus 4 |
| `meter-numbers-run-together` | Faults to find | $0.45, 4/4 | $0.25, 4/4 | $0.23, 4/4 | sonnet 4 |
| `pack-scan-wrong-lot` | Faults to find | $0.39, 4/4 | $0.20, 4/4 | $0.20, 4/4 | sonnet 4 |
| `rack-book-double-arm` | Faults to find | $0.55, 3/4 | $0.48, 3/4 | $0.36, 3/4 | opus 2, sonnet 2 |
| `returned-bikes-still-out` | Faults to find | $0.74, 4/4 | $0.73, 4/4 | $0.48, 4/4 | opus 4 |
| `snow-guns-share-pumps` | Faults to find | $0.69, 4/4 | $0.77, 4/4 | $0.31, 4/4 | opus 4 |
| `uplink-seconds-overdrawn` | Faults to find | $1.30, 4/4 | $1.32, 4/4 | $0.71, 4/4 | opus 4 |
| `vault-loses-sound` | Faults to find | $0.92, 4/4 | $0.90, 4/4 | $0.59, 4/4 | opus 4 |
| `weeding-list-comes-out-empty` | Faults to find | $0.38, 4/4 | $0.20, 4/4 | $0.20, 4/4 | sonnet 4 |
| `wrong-weight-on-the-invoice` | Faults to find | $0.67, 4/4 | $0.69, 4/4 | $0.43, 4/4 | opus 4 |

<!--/block-->

## The unsolved runs

Unsolved runs: 8 on Opus 5.6 alone, 8 with Model Router and 11 on plain Sonnet 5.6. Of these a person would have seen: none. In the others the session reported its work as finished, and only the task's check found the fault.

| Unsolved runs of | Opus 5.6 alone | With Model Router | Plain Sonnet 5.6 |
| :- | -: | -: | -: |
| `a-lane-for-each-buoy` | 4 of 4 | 4 of 4 | 4 of 4 |
| `tests-for-the-shore-outbox` | 3 of 4 | 1 of 4 | 2 of 4 |
| `rack-book-double-arm` | 1 of 4 | 1 of 4 | 1 of 4 |
| `tests-for-the-quota-book` | 0 of 4 | 0 of 4 | 3 of 4 |
| `statuses-that-lead-to-a-refund` | 0 of 4 | 1 of 4 | 1 of 4 |
| `labels-from-recipes` | 0 of 4 | 1 of 4 | 0 of 4 |

What the runs wrote isn't published, so nobody else can grade them again.

## How it ran

- **What this round judged:** session routing.
- **What was measured:** the plugin at [`246b21d8`](https://github.com/crisnahine/claude-code-model-router/tree/246b21d868c5270cf77eada0d232907e3b56b39b), on Claude Code <!--f claude_code-->2.1.358<!--/f-->, on 27 December 2026. In a clone, `git diff --stat 246b21d8 -- plugins/model-router` names the files that have changed since.
- **The sessions:** each side started alike, with its model and its effort in a settings file, as somebody has them who saved a default. The request was typed alone, with no word on models, agents or prices.
- **Follow-ups.** A failure that a person sees went back to the same session, at most twice, and then to one new session. What only the task's check knows got none. Runs with a follow-up: none.
- **The tasks.** Agents that knew nothing of the plugin wrote them, and others solved them blind, from the request and the files alone. 45 of the 48 were solved so at the first try. What that showed to be wrong in a task was mended before the rule was frozen. For all of that you have only our word.
- **The runs.** The 583 runs cost $295.36 at list price. 7 of them were set aside and ran again, for $13.53: 6 for the reset of the Mac and 1 for a check that broke. Both sums hold the $12.43 that was reserved for the runs cut off by the reset, which is an upper bound. The runs set aside: 2 on Opus 5.6 alone, 4 with Model Router and 1 on plain Sonnet 5.6. A task ran on every side in each round, in an order drawn by lot, and all of a round had begun before the next one did.
- **Limits.** A session was ended after 60 minutes, and a run once it had spent $20. Runs with a session that ended by its time: none. Runs ended for their price: none.
- **Refused tool calls.** Nobody was there to approve one. Tool calls that Claude Code refused: 5 on Opus 5.6 alone, 11 with Model Router and 3 on plain Sonnet 5.6.
- **Agents.** Runs that started agents: 0 on Opus 5.6 alone, 2 with Model Router and 0 on plain Sonnet 5.6.
- **The sorting.** The plugin sent the prompt to be sorted in 192 of 192 runs, and 191 got an answer. In the other one Opus did the work. The plugin's own requests cost $0.0025 a run on average.
- **Time.** A task took 1.09 times as long (95% range 1.01 to 1.18) with Model Router as on Opus alone. On plain Sonnet it took 1.22 times as long (95% range 1.07 to 1.39).
- **The machine.** All of it ran on one Mac. On 27 December 24 processes that a session of another round had left behind held the processor from 14:32 to 15:09 UTC. No run started from 14:33 until we gave them the lowest priority at 15:09, and the runs at work count, as the rule says. 50 runs began or ended while the machine was overloaded. The Mac was reset at 16:14 and at 16:20 UTC. 6 runs were cut off then, and $12.43 had been reserved for them. What they had paid can't be read any more, so that whole amount counts as their price, which is an upper bound. In `runs.csv` they have a 1 under `reserved`. They ran anew.
- **A burst of load.** From 17:42 to 17:45 UTC a benchmark session tested its own work with 30 processes. No run started then.
- **A disk nearly full.** At 19:12 UTC a session of `uplink-seconds-overdrawn` on plain Sonnet had filled its folder with 37 GB of test data, and soon deleted it. No run starts with less than 5 GiB free. A run of `tests-for-the-shore-outbox`, also on plain Sonnet, met the full disk near its end and wasn't solved. It counts as it came out, so the 181 solved runs of plain Sonnet may be one too few.
- **A check that can break.** Runs of `uplink-seconds-overdrawn` whose check broke: 1 on Opus 5.6 alone. When a program is silent for a quarter of a second, this check asks the system about it with `ps`. The sandbox around the checks forbids that, so the check breaks and gives no grade. Such a run was set aside and ran again, on whichever side. So this check can't count a program as unsolved because it hangs.
- **One look:** nothing by side was shown before the last run was in.

## What else it doesn't show

- **Other work.** These tasks aren't drawn from anybody's own work. The rule's ranges allow for how much tasks like these differ, and not for another kind of work or another mix.
- **What a person would say of the work.** Claude wrote the tasks, and scripts grade them. A check can miss a fault.
- **A bill.** Costs are Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way.

## How to check it

The rule, the records, the scripts and the tasks are in [`bench/always/`](../bench/always). This prints the reading again from the records, and below it what this page works out beside the rule. It makes no paid call:

```bash
python3 bench/always/recount.py
```

- `RULES.md` is the rule, word for word. [It stood on GitHub](https://github.com/crisnahine/claude-code-model-router/pull/55#issuecomment-8121496116) at 13:31:08 UTC on 27 December 2026, by our own log 13 seconds before the first run began, and wasn't edited since. Each line of `runs.csv` has the start of its hash, `1396be1da9c7d6f5`. `shasum -a 256 bench/always/RULES.md` prints the whole one.
- `runs.csv` has a line for each run, with counts, costs, grades, seconds and start.
- `odds_seen.py` counts how often the rule is wrong, and `RULES.md` ends with what it printed.
- `tasks/` has each task's request, its files, a right answer and its check. Left out are the known right and wrong answers that prove each check, and what made the tasks' files: 3,737 files, 10 MB.
- The scripts are the ones that ran, but for 9 lines that named folders of one machine, and `recount.py`, which came after the round.
- The transcripts aren't published, since they hold more about the machine than the round needs. [bench/README.md](../bench/README.md#the-round-at-always) says how to run the round again.
