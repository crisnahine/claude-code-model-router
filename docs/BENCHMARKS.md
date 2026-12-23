<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a> &nbsp;&middot;&nbsp; Next: <a href="TESTING.md">Testing</a></p>
<!-- End of page head. -->

# Benchmarks

Model Router 0.3.0 has not been measured yet, so we claim no saving and no gain in quality for it.

[The page at the tag v0.2.9](https://github.com/crisnahine/claude-code-model-router/blob/v0.2.9/docs/BENCHMARKS.md) has the last published round. It measured 0.2.9, which chose models by other rules, and its verdict was "no difference shown". 0.2.9 solved 93 of 96 runs and Claude Code's defaults 92. 5 of the round's checks could fail a right answer, so read those numbers with care.

## What will be measured

Two questions: does a session cost less with the router, and is its work as good? Each task in [`bench/tasks/`](../bench/tasks) runs several times under each configuration, and a script checks what each run leaves. Cost is what Claude Code reports, at list price.

- `plugin-plain`: Model Router as shipped, sent the task alone: what a user gets.
- `plugin`: Model Router as shipped, told to hand the work to subagents.
- `defaults-plain`: No plugin, sent the task alone: what a user gets without Model Router.
- `defaults`: No plugin, told to hand the work to subagents, which inherit the session's model.
- `haiku-medium`: No plugin, told to hand the work to subagents, every one forced to Haiku at medium effort.
- `sonnet-medium`: No plugin, told to hand the work to subagents, every one forced to Sonnet at medium effort.

The router is judged against Claude Code without it, given the same prompt: `plugin-plain` against `defaults-plain` and `plugin` against `defaults`. The configurations that force one model on every agent show what a simpler choice would do.

## How a verdict is reached

The rule is fixed before the first run that counts. The router gets one verdict against each baseline.

- A task counts as solved only when its check passes. A run that the time limit or the budget cap stopped counts as failed, whatever its files hold.
- The router's runs and the baseline's are paired by task. The pass-rate gap is the mean of the tasks' gaps. The cost gap is the mean of the tasks' log ratios of mean cost a run.
- The study is read after 4, 6, 8 and 10 runs of each task, on those first runs, and the first look that decides ends it. Runs past 10 are not read.
- **WIN**: a run costs less beyond noise, and the lower bound of the pass-rate gap is above minus 10 points. Both bounds use z 2.9, 2.5, 2.2 and 2.0 at the four looks.
- **LOSE**: the pass rate is behind beyond noise, or a run costs more beyond noise and the upper bound of the pass-rate gap is below plus 10 points. The bounds use z 2.5 before the last look and 1.96 at it.
- As a screen for harm, an exact one-sided test at 5% that puts the solved runs behind the baseline's is a LOSE too. So a gap that the margin allows can still lose.
- **No difference shown**: anything else. It doesn't mean that the two are equal. A pass-rate gap under minus 7 points at a look before the last ends the study here.
- **No verdict**: the runs can't be compared. The line then says why, such as two Claude Code versions, two plugin builds, another budget, or code with uncommitted changes.
- Nor is there a verdict when Bash was denied in more than 25% of either's runs, or when runs of the baseline that were stopped would decide it.
- Pass-rate bounds come from every way to draw the tasks, and then each task's runs, with replacement. Each task's runs get one solved and one failed run added, so a task solved every time still has spread.
- The cost bound is a Student t bound with one degree of freedom less than there are tasks, so it needs at least 2 tasks.
- A row is LOSE when any baseline beats the router, and WIN only when the router beats every baseline. A configuration that forces one model on every agent is read the same way but decides nothing.

[bench/README.md](../bench/README.md) says how a run works, and how to run one.
