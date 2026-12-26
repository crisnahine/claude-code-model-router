<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_0.3.2.md">Benchmark of 0.3.2</a></p>
<!-- End of page head. -->

# Benchmarks

By the round that this page describes, Model Router 0.3.2 has not been measured yet. A shorter one of 26 December 2026, with a rule of its own, asked what the option session_routing costs and solves on 40 single requests: [the benchmark of 0.3.2](BENCHMARK_0.3.2.md). With session_routing at auto, Model Router won this benchmark: it cost less, and what it solved stayed within the limit. On these 40 tasks, each typed plainly into an Opus 5.6 session at medium, 6 times a side, a task cost 22% less on average with Model Router and session_routing at auto until it was solved. The 95% range is 14% to 29% less. All tasks together cost 0.86 times as much. A plain Sonnet 5.6 session did the same tasks for 0.53 times the cost of the Opus session (95% range 0.51 to 0.55) and solved 234 of 240 runs. Against that Sonnet session the work cost 1.48 times as much with Model Router (95% range 1.35 to 1.63). Without that option we claim no saving: the round of 0.3.1 found no proven difference in cost.

[The page at the tag v0.2.9](https://github.com/crisnahine/claude-code-model-router/blob/v0.2.9/docs/BENCHMARKS.md) has the last full round. It measured 0.2.9, which chose models by other rules, and its verdict was "no difference shown". 0.2.9 solved 93 of 96 runs and Claude Code's defaults 92. At least 9 of the round's 24 checks could fail a right answer, so read those numbers with care.

[Late answers](LATE_ANSWERS.md) is a test of its own: is Sonnet still right late in a long conversation? It says nothing about what the plugin costs or saves.

## What will be measured

Two questions: does a session cost less with the router, and is its work as good? Each task in [`bench/tasks/`](../bench/tasks) runs several times under each configuration, and a script checks what each run leaves. Cost is what Claude Code reports, at list price. Claude Code tells the main conversation of each run its budget and what it has spent so far, since each has a hard cap (`--max-budget-usd`). An agent is told the same from its first tool call on. A session without the cap isn't told, and may spend more freely.

- `plugin-plain`: Model Router as shipped, sent the task alone, as a user would type it.
- `plugin`: Model Router as shipped, told to hand the work to subagents.
- `defaults-plain`: No plugin, sent the task alone, as a user would type it.
- `defaults`: No plugin, told to hand the work to subagents, which inherit the session's model.
- `haiku-medium`: No plugin, told to hand the work to subagents, every one but a fork forced to Haiku, at medium effort unless a call names another.
- `sonnet-medium`: No plugin, told to hand the work to subagents, every one but a fork forced to Sonnet, at medium effort unless a call names another.

The router is judged against Claude Code without it, given the same prompt: `plugin-plain` against `defaults-plain` and `plugin` against `defaults`. The configurations that force one model on every agent show what a simpler choice would do.

## How a verdict is reached

The rule is fixed before the first run that counts. The router gets one verdict against each baseline.

- A task counts as solved only when its check passes. A run that the time limit or the budget cap stopped counts as failed, whatever its files hold.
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
