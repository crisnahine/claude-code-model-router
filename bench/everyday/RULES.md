# The rules of the everyday benchmark, fixed before the first paid run

`run.sh free` freezes this page, the code, the plugin and the tasks. Each row carries the hash of this page and of the plugin. A change after `main` has begun is a new study. The rule is `rule.py`; the reading and the simulation both use it.

## The question

Somebody has Claude Code open on Opus 5.6, as it comes, and types a request. Does the same work cost less with Model Router, and is it as good?

## What runs

- **Arms:** an Opus 5.6 session without Model Router; the same session with Model Router and its option `session_routing` at `auto`; and a Sonnet 5.6 session without Model Router. The third is there because anybody could type `/model sonnet` instead. No effort is set in any, so all are at medium.
- **Tasks:** 40, written for this round and never run before it with any arm. 25 are larger: six that are answered from files, six reviews, seven that build, six with a fault to find. 15 are small requests of an ordinary day: two questions about code, two about data and logs, three small changes, four small bugs, two on tests and tidying, two on docs and config. They were written, solved blind and mended by other agents than those that shaped the plugin. None is from an earlier round or a try-out, and nobody looked at how the plugin sorts them before the round. Each counts the same.
- **Typed plainly:** the session gets the request alone. No command, no word on agents, models, efforts or prices.
- **Runs:** six of each task in each arm. A block is one task once in every arm, one after another by the same process. All tasks have their first block before any has its second. In every six blocks each of the six orders of the arms stands once.

## What a run costs

Everything its session spends at list price until the work is solved: the conversation, agents, cache, the plugin's own text and its own requests, follow-ups. What Claude Code counts beyond its transcripts, such as the plugin's request that sorts the work, is added.

- **A failure the person sees** goes back to the same session with "This isn't done yet:" and what they saw, at most twice, then to one new session in the same folder. They see: a file that isn't there or can't be read, a shipped test that fails (with its output), no file changed, a session past its time (60 minutes), a session that ended without an answer, or a last line NOT DONE.
- **A failure that only the task's own check knows** gets no follow-up, since nobody would see it. It counts as not solved.
- **Every run that isn't solved**, seen or not, never mended or ended for its price ($12), is charged one more plain run of that task, in any arm. What was spent without that charge is printed beside it.

A task's cost in an arm is the mean of its runs.

## What is no result

A run that met a plan limit, an API or network error (an agent's too), another effort than medium, another model than its arm allows, a plugin that didn't load or was changed, a check that broke, a kill, a stop or the ceiling. It is set aside, its money stays on record, and it runs again. Three of the kinds that don't pass by themselves stop the step for a look, and so do three runs in which the plugin seems to have sorted nothing; those count. The page says how many runs were set aside in each arm.

## The rule

**Cost.** Over the tasks: the mean of ln(Model Router/plain) and the mean of the difference in dollars, each with its one-sided 97.5% limits by Student's t.

- **costs less:** both upper limits are below zero, also with any one task left out. **costs more:** both lower limits are above zero, also with any one task left out. **no proven difference:** all else.

**Quality.** Over the tasks: the mean difference in the share of solved runs. The most that Model Router may solve less often is the larger of two one-sided 97.5% limits, one by Student's t over the tasks, one exact (Clopper-Pearson) over the blocks that plain alone solved, less the share that Model Router alone solved.

- **solves fewer:** the upper limit by Student's t of the difference is below zero. This comes first, however small the difference. **kept:** else, if that most is at most 10 in 100. **not shown:** all else.

**Model Router wins** if it costs less and quality is kept. Nothing else is a win.

- One look, after `main` is whole or its ceiling holds no more block. At least 12 tasks. Blocks that lack a run are left out.
- Nothing by arm is shown before that look: no price, no count of solved runs, no model.
- The result is published whichever way it goes.

## What may be said

| When | The sentence |
| :- | :- |
| a win | With session_routing at auto, Model Router won this benchmark: it cost less, and what it solved stayed within the limit. |
| all else | With session_routing at auto, Model Router didn't win this benchmark. |
| costs less | On these N tasks, each typed plainly into an Opus 5.6 session at medium, N times a side, a task cost N% less on average with Model Router and session_routing at auto until it was solved (95% range N% to N% less). All tasks together cost N times as much. |
| costs more | On these N tasks, each typed plainly into an Opus 5.6 session at medium, N times a side, a task cost N% more on average with Model Router and session_routing at auto until it was solved (95% range N% to N% more). All tasks together cost N times as much. |
| no proven difference | With Model Router and session_routing at auto we found no proven difference in cost: a task cost N times as much on average as without (95% range N to N, N tasks). All tasks together cost N times as much. |
| fewer than 12 tasks | Too few tasks were finished to say anything about cost (N, and 12 are needed). |
| quality kept | With Model Router N of N runs were solved, and without it N. At most it solves N in 100 fewer (97.5% limit), and 10 was the most we allowed. |
| not shown | With Model Router N of N runs were solved, and without it N. These runs can't rule out that it solves N in 100 fewer, and 10 was the most we allowed. |
| solves fewer | With Model Router N of N runs were solved, and without it N. It solves fewer. |
| a task that it failed at least half of the time and plain never | TASK: with Model Router N of N runs failed, and without it none. |
| always | A plain Sonnet 5.6 session did the same tasks for N times the cost of the Opus session (95% range N to N) and solved N of N runs. |
| always | Against that Sonnet session the work cost N times as much with Model Router (95% range N to N). |
| always | The first answer was already right in N of N runs with Model Router, in N without it, and in N on plain Sonnet. |
| always | Counting only what each session spent, solved or not, a task cost N times as much on average with Model Router. |
| always | Other tasks can come out differently: how much is saved depends on how many of them the plugin keeps on Opus. |
| always | Each session had one request and at most three follow-ups. In a long conversation the first hard request moves it to Opus, where it stays, so less is saved there, or nothing. This round didn't measure that. |
| always | The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no CLAUDE.md. |
| always | Model Router ran the conversation on MODELS. |

The sentences on Sonnet stand on every page that has one on cost. Not to be said, whatever comes out: "same quality", "equal", "up to", a saving on anybody's bill, or a saving without its setting: `session_routing` at `auto`, in an Opus session.

## How often the rule is wrong

`sim.py`, 3,000 studies a cell, with the rule's own code: 40 tasks, six runs a side, a run's price spread by 0.30. These rates hold for the tasks as they are. For other tasks drawn at random they are higher, which is why the sentences speak of these tasks.

| True cost, says less / more in % | x1.15 | x1.0 | x0.9 | x0.85 | x0.8 | x0.7 | x0.6 |
| :- | :- | :- | :- | :- | :- | :- | :- |
| tasks' own ratios spread by 0.2 | 0 / 77 | 0.4 / 1.1 | 34 / 0 | 75 / 0 | 96 / 0 | 100 / 0 | 100 / 0 |
| tasks' own ratios spread by 0.35 | 0 / 43 | 0.2 / 1.0 | 7.9 / 0 | 26 / 0 | 57 / 0 | 95 / 0 | 100 / 0 |
| tasks' own ratios spread by 0.5 | 0 / 29 | 0.1 / 1.5 | 1.5 / 0.1 | 7.1 / 0 | 19 / 0 | 62 / 0 | 94 / 0 |
| tasks' own ratios spread by 0.35, and 5 runs in 100 unsolved on both sides | 0 / 44 | 0.3 / 1.1 | 7.3 / 0 | 23 / 0 | 49 / 0 | 93 / 0 | 100 / 0 |

| Nothing saved in all: what cheap tasks save, dear ones lose | says less / more in % |
| :- | :- |
| 20% off on three quarters of the tasks | 1.7 / 0 |
| 40% off on three quarters of the tasks | 1.3 / 0 |

| Says that quality is kept, in % | plain fails 0 in 100 | plain fails 2 in 100 | plain fails 5 in 100 | plain fails 10 in 100 |
| :- | :- | :- | :- | :- |
| the plugin fails as often | 100 | 98 | 97 | 95 |
| it fails 10 in 100 more, on every task a little | 0 | 0.4 | 2.1 | 2.8 |
| it fails 10 in 100 more, on six tasks | 0 | 0 | 0.1 | 0.0 |
| it fails 10 in 100 more, on three tasks | 0 | 0 | 0.1 | 1.0 |
| it fails 15 in 100, on every task | 0 | 0 | 0 | 0 |
| it fails 15 in 100, on four tasks | 0 | 0 | 0 | 0 |
