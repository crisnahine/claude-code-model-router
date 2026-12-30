<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_SETTINGS_2026-12.md">Benchmark of the settings</a></p>
<!-- End of page head. -->

# Benchmarks

**The newest result for single requests, of December 2026: Model Router won against Opus 5.6 alone.** With its option `session_routing` at `always`, a task cost 25% less on average (95% range 18% to 31%), and all 48 tasks together 16% less in dollars. It solved 184 of 192 runs, and Opus alone 184. Plain Sonnet 5.6 cost 44% less and solved 181. Against plain Sonnet the work cost 34% more per task with Model Router, and 43% more in dollars. It solved 1.6 runs in 100 more (95% range 1.9 in 100 fewer to 5.1 in 100 more). By the same rule plain Sonnet would have won against Opus too, at a lower price. The measured build sorted prompts as this version does. `auto` sorts the same way where it acts. [Read the benchmark on Opus 5.6](BENCHMARK_OPUS_5.6.md). By the longer round that this page describes below, this version has not been measured yet.

By default the option is at `auto`. That sorts prompts the same way, but only in [an Opus 5.6 session at `medium` effort or below where nothing names a model](GUIDE.md#session-routing), and not in `claude -p`. **Where the option doesn't act we claim no saving in an Opus session**: our rounds without it proved none there.

**In a Fable 5.2 session work with agents cost 50% less with no option changed.** Model Router won that round, of December 2026, by a rule fixed before the first paid run. It ran 20 tasks that a command starting agents set off, at `medium` effort, with and without Model Router, in a Fable 5.2 and in an Opus 5.6 session. In the Fable 5.2 session a task cost 50% less on average with Model Router (95% range 43% to 56%). In the Opus 5.6 session it cost 13% less (2% to 23%), but in dollars that isn't proven ($0.47 less to $0.13 more a task), so we claim no saving there. Each side solved 21 of 21 tasks, one run each, so these tasks can't show a loss of quality. One of them, a hard one, isn't in the cost. The tasks don't show that you need Fable, since plain Opus 5.6 solved them too, for $45.89, against $49.21 on Fable with Model Router. Before the round we had read sessions on these tasks, and then changed the plugin's guide for Claude in one line. So the round doesn't tell what it saves on other work. [Read this before you quote it](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md#before-you-quote-this).

**An earlier version had won the same tasks in a Fable 5.2 session.** In December 2026 it took off 44% a task at medium effort and 70% at `xhigh`. With it at `xhigh` the work cost 1.01 times as much as without it at medium (95% range 0.85 to 1.21), and a plain Opus 5.6 session solved the same tasks for less. In the table it counts with the first run of each task, and three tasks ran twice more. Of the 6 repeats on each side, 3 failed without Model Router and none with it. [Read this before you quote it](BENCHMARK_FABLE_5.2.md#before-you-quote-this).

| What was compared | Verdict | Cost | Solved |
| :- | :- | :- | :- |
| [The settings, 30 December 2026](BENCHMARK_SETTINGS_2026-12.md): `prompt_effort` at `on`, then with two levels, against `off`, in conversations of six prompts in an Opus 5.6 session at `xhigh` | **Better**, by a rule fixed first | **25% less** per conversation (98.3% range 9% to 38%) | 48 of 48 prompts, against 48 |
| The same round: `session_routing` at `always` against `auto`, in these conversations | Undecided | 13% less per conversation, not proven | 48 of 48, against 48 |
| The same round: `prompt_effort` at `on`, then with two levels, on 14 tasks that look ordinary and need care | Quality holds, by a rule fixed first | 28% less per task | 111 of 112 by either fair reading of two tasks, against 112. As the checks were: 107, against 104 |
| [Opus 5.6, 27 December 2026](BENCHMARK_OPUS_5.6.md): 48 requests in an Opus 5.6 session, with the option at `always` and without the plugin | **Won**, by a rule fixed first | **25% less** per task, 16% less in all | 184 of 192, against 184 |
| The same round: plain Sonnet 5.6 against Opus 5.6, both without the plugin | Would have won too | 44% less per task, 41% less in all | 181 of 192, against 184 |
| [Opus 5.6, 26 December 2026](BENCHMARK_OPUS_5.6_2026-12-26.md): 40 everyday requests in an Opus 5.6 session, with the option at `auto` on an earlier build, and without the plugin | **Won**, by a rule fixed first | **22% less** per task, 14% less in all | 233 of 240, against 237 |
| The same round: plain Sonnet 5.6 against Opus 5.6, both without the plugin | Would have won too | 47% less per task, 46% less in all | 234 of 240, against 237 |
| [Opus 5.6, work with agents](BENCHMARK_0.3.1.md): 21 long tasks that start agents, as installed, at medium effort | No proven difference | 6% less per task over 20 of them, not proven | 21 of 21, against 21 |
| The same round: these tasks at `xhigh` | No proven difference | 20% less per task over 20 of them, but more dollars in all | 20 of 21, against 21 |
| [Fable 5.2, work with agents](BENCHMARK_FABLE_5.2.md): the same tasks in a Fable 5.2 session, at medium effort | **Costs less**, by a rule fixed first | **44% less** per task over 20 of them (34% to 52%) | 21 of 21, against 20 |
| The same round: these tasks at `xhigh` | **Costs less** | **70% less** per task over 20 of them (63% to 75%) | 21 of 21, against 19, where two runs were ended for their price |
| [Fable 5.2 and Opus 5.6, work with agents, December 2026](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md): the same tasks with a newer build, in a Fable 5.2 session at medium effort | **Won**, by a rule fixed first: costs less | **50% less** per task over 20 of them (43% to 56%) | 21 of 21, against 21 |
| The same round: in an Opus 5.6 session | No proven difference in dollars | 13% less per task over 20 of them (2% to 23%) | 21 of 21, against 21 |
| [0.2.9](https://github.com/crisnahine/claude-code-model-router/blob/v0.2.9/docs/BENCHMARKS.md): the last full round, on a version that chose models by other rules. At least 9 of its 24 checks could fail a right answer | No difference shown | No difference shown | 93 of 96, against 92 |
| [Late answers](LATE_ANSWERS.md): Sonnet against Opus late in two long sessions, without the plugin | Passed | Not its question | 20 of 20, against 20 |

## The longer round

It asks two questions: does a session cost less with the router, and is its work as good? [The strategy](STRATEGY.md#still-open) says which round comes next. Each task in [`bench/tasks/`](../bench/tasks) runs several times under each configuration, and a script checks what each run leaves. Cost is what Claude Code reports, at list price. Claude Code tells the main conversation of each run its budget and what it has spent so far, since each has a hard cap (`--max-budget-usd`). An agent is told the same from its first tool call on. A session without the cap isn't told, and may spend more freely.

- `plugin-plain`: Model Router as shipped, sent the task alone, as a user would type it.
- `plugin`: Model Router as shipped, told to hand the work to subagents.
- `defaults-plain`: No plugin, sent the task alone, as a user would type it.
- `defaults`: No plugin, told to hand the work to subagents, which inherit the session's model.
- `haiku-medium`: No plugin, told to hand the work to subagents, every one but a fork forced to Haiku, at medium effort unless a call names another.
- `sonnet-medium`: No plugin, told to hand the work to subagents, every one but a fork forced to Sonnet, at medium effort unless a call names another.

The router is judged against Claude Code without it, given the same prompt: `plugin-plain` against `defaults-plain` and `plugin` against `defaults`. The configurations that force one model on every agent show what a simpler choice would do.

## How a verdict is reached

The rule is fixed before the first run that counts. The router gets one verdict against each baseline.

- A task counts as solved only when its check passes. Some checks allow a slip or two. A run that the time limit or the budget cap stopped counts as failed, whatever its files hold.
- The router's runs and the baseline's are paired by task. The pass-rate gap is the mean of the tasks' gaps.
- The cost of a run is compared twice, on each task's mean. The tasks' log ratios weigh every task the same. Their differences in dollars say whether all the tasks together cost less.
- The study is read after 4, 6, 8 and 10 runs of each task, on those first runs, and the first look that decides ends it. Runs past 10 are not read.
- **WIN**: a run costs less beyond noise in both comparisons, and the lower bound of the pass-rate gap is above minus 10 points. All three bounds use z 2.9, 2.5, 2.2 and 2.0 at the four looks.
- **LOSE**: the pass rate is behind beyond noise, or a run costs more beyond noise in both comparisons and the upper bound of the pass-rate gap is below plus 10 points. The bounds use z 2.5 before the last look and 1.96 at it.
- As a screen for harm, an exact one-sided test at 5% that puts the solved runs behind the baseline's is a LOSE too. So a gap that the margin allows can still lose.
- **No difference shown**: anything else. It doesn't mean that the two are equal. A pass-rate gap under minus 7 points at a look before the last ends the study here.
- **No verdict**: the runs can't be compared. The line then says why, such as two Claude Code versions, two plugin builds, another budget, or code with uncommitted changes.
- Nor is there a verdict when Bash was denied in more than 25% of either's runs, or when runs of the baseline that were stopped would decide it.
- Pass-rate bounds come from every way to draw the tasks, and then each task's runs, with replacement. Each task's runs get one solved and one failed run added, so a task solved every time still has spread.
- Each cost bound is a Student t bound with one degree of freedom less than there are tasks, so it needs at least 2 tasks.
- A row is LOSE when any baseline beats the router, and WIN only when the router beats every baseline. A configuration that forces one model on every agent is read the same way but decides nothing.

How often this rule is right or wrong, in 2,000 made-up studies of each kind ([`bench/simulate.py`](../bench/simulate.py)). Each has 35 tasks, a run is solved 9 times in 10, and costs spread as in the round of 0.2.9:

- A router that costs the same and solves as much: WIN in 3% and LOSE in 7% of the studies. The screen for harm is read at every look, so over a whole study a false LOSE is likelier than its 5%.
- One that saves on small tasks and pays as much more on dear ones: WIN in 7% and LOSE in 8% of the studies.
- One that costs 40% less but solves 10 points less: WIN in under 1% and LOSE in 91% of the studies.
- One that costs 15% less and solves as much: WIN in 88% and LOSE in 7% of the studies.

[bench/README.md](../bench/README.md) says how a run works, and how to run one.
