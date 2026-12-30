# Does the work suffer on prompts that are sorted as ordinary: the rules, fixed before the first paid run

**Question:** `prompt_effort` and `session_routing` save money by sending ordinary prompts down. Some of those need care all the same. How much work goes wrong on them, for somebody who keeps a session on Opus 5.6 at `xhigh`?

**Runs:** Claude Code 2.1.358 with the plugin, one request in each session. Every task runs eight times in each arm, in an order drawn by a seed. All arms have their first run of a task before any has its second. Where anybody sees at once that the work isn't done (nothing was changed, a file that was asked for is missing, a shipped test fails), up to two follow-ups go into the same session and then one into a new one. Their cost counts too.

| Arm | `session_routing` | `prompt_effort` |
| :- | :- | :- |
| today | `auto`, which does nothing at `xhigh` | `off` |
| effort | `auto` | `on` |
| routing | `always` | `off` |

**The tasks** are of two kinds, and picked before this round:
- Those among the 131 graded tasks that aren't easy for today's models, and whose prompt the sorter had called ordinary in at least half of its runs.
- Those among 22 new tasks, written to look ordinary and be hard, whose prompt the sorter called ordinary in a trial run with `prompt_effort` on. The others stay at `xhigh` in every arm but by chance, so they would show no difference. The page says how many of the 22 that were.

No trial run counts here.

**The figure:** for each task the share of its eight runs that solved it, and the difference between an arm and today. The mean of these differences stands with its 95% range over the tasks, since eight runs of one task aren't eight tasks.

- **Holds:** the range stays above 20 fewer in 100, and the mean above 7 fewer in 100.
- **Suffers:** the whole range lies under 0.
- **Undecided:** anything else.

A setting that suffers here can't be the default, whatever it saves. One that is undecided stays off by default unless the round of 48 mixed tasks and the one of whole conversations both find it as good as today.

**Also read, without a verdict:** the cost of a run and of a solved task, the time, and where each run went.

**It is published whichever way it goes.**

**What it can't show:** a loss of 5 or 10 in 100. For that some hundreds of tasks would be needed. Nor how often people's own prompts are like these.
