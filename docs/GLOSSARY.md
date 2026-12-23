<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="ARCHITECTURE.md">Architecture</a> &nbsp;&middot;&nbsp; Next: <a href="SECURITY.md">Security</a></p>
<!-- End of page head. -->

# Glossary

What the project's own words mean. The [guide](GUIDE.md) says how to use each thing, and [ARCHITECTURE.md](ARCHITECTURE.md) where its code is.

## The plugin

**Alias**: a model's short name: `haiku`, `sonnet`, `opus` or `fable`. The router sends aliases, and Claude Code picks the version.

**Book**: the record of one conversation that the router keeps: its switch, what Claude was told, the runs and the unchecked work.

**Call**: one request to start an agent. An Agent call starts a subagent or a teammate, and a workflow script starts its own.

**Cap**: the `max_tier` option, the strongest model an agent may run on.

**Clamp**: to move a pick to the strongest usable model at or under it, or to the next one up where there is none.

**Delegation**: the main conversation handing work to agents. The router leaves it to Claude, unless the `delegation` option is `on`.

**Delegation note**: with `delegation` at `on`, what Claude reads once in a conversation that has done a lot of work with no agent. It says which work suits an agent, and brings the table when Claude doesn't have it.

**Exact ID**: a full model ID, such as `claude-opus-5-6`, in place of an alias.

**Family**: all versions of one model: Haiku, Sonnet, Opus or Fable. The options call it a tier.

**First-run line**: the strongest model a call gets when it names none and is no redo: the strongest usable one below the session's model.

**Floor**: the `min_tier` option, the weakest model an agent may run on. A cap weaker than the floor wins.

**Fork**: an agent that starts with a copy of the conversation and runs on its model. A skill with `context: fork` starts an agent too.

**Held**: kept inside a limit. A held value of a project's file is one the router didn't apply.

**Ladder**: the levels in order, each with its model and effort. The pane draws the models as one.

**Level**: how much reasoning a piece of work needs: lookup, standard, complex, hardest or frontier. Each level has a model and an effort.

**Limits**: the cap and the floor together.

**Mod**: plugin code that runs inside Claude Code. Model Router's mod does the whole job where Claude Code loads it.

**Model health**: what earlier runs showed of each model: errors, and runs that went to another model.

**Override file**: `model-router.json`, in your `~/.claude` folder or in a project's `.claude` folder. It changes models, levels and rules. A project's file can only raise a call.

**Pane**: the view that `/model-router view` opens, with the models and the agents that ran on each.

**Pick**: the model and effort the router chooses for a call.

**Pin**: a model set outside the call: in an agent's own file, or by an environment variable for many agents at once.

**Read-only agent**: one that can't edit, write or run commands, and the built-in Explore, Plan, web-fetch and claude-code-guide. A call to one that names no model runs at lookup.

**Recommended setup**: a model, with the lowest effort for it, that suits a session that plans and delegates: Opus or Fable at `medium`, or Sonnet at `high`.

**Redo**: a call whose `description` starts with "Redo:". It runs one step above the run it repeats, effort first, then the model.

**Registry**: the models and levels the router knows, from `config/models.json` and the override files.

**Role agent**: one of the plugin's five agents: `scout`, `verifier`, `implementer`, `architect` and `reviewer`. Each has its own model and effort.

**Routed around**: left out for a day, after two calls failed on the model or two runs went to another one. Calls go to another model meanwhile.

**Rule**: an override file's entry for one agent: a `model`, a `level`, or `route: false` to leave the agent alone.

**Session bound**: with no cap set, the strongest model a call may run on: the session's own, or a stronger one you asked for.

**Session check**: the question a new session asks when it runs below the recommended setups. It is off unless the `session_check` option is `ask`.

**Session's model**: the model the main conversation runs on.

**Settings hooks**: commands Claude Code runs at an event. They route the calls where the mod isn't loaded, and need Node.js for it.

**Shell guard**: the script that keeps to the limits where neither the mod nor Node.js runs. It routes nothing, and refuses a call it can't tell is inside.

**Start note**: the lines the router adds for an agent as it starts, such as what counts as a real check. The role agents get none.

**Step guard**: the part of the mod that holds each request of a running agent to the limits, whatever started the agent.

**Stop check**: the ask Claude gets before it ends a turn when an agent changed files and nothing has checked them since. The `verify_gate` option turns it off.

**Strength**: a model's place in the ranking, from Haiku at 1 to Fable at 4.

**Table**: the list Claude reads of which model and effort fits which kind of work.

**Teammate**: an agent of an agent team, which works beside the main conversation. It starts no lower than standard.

**Unchecked work**: project files an agent changed that no test, type check, linter or review has covered since.

**Usable**: inside the limits, open in your model lists (`availableModels` and `deniedModels`), and not routed around.

**Work call**: a tool call of the main conversation that reads, searches, edits, runs a command or fetches a page. These count toward the delegation note.

**Workflow stage**: an agent that a workflow script starts.

## The benchmark

**Baseline**: a way of running Claude Code without the router, in `bench/configs.json`: `defaults-plain` (no plugin, the brief alone) and `defaults` (no plugin, told to delegate, subagents on the session model). A forced-model arm such as `haiku-high` is a control: the page prints it for reference and it sets no status or rank.

**Broken run**: a run whose pass check broke, by exiting 2 or failing to start (`run.grade`). It is left out of the tables and counted in a note.

**Cost per solved task**: a configuration's total spend divided by its solved runs.

**Known answers**: the `right/` and `wrong/` answers beside a task's pass check, which a test makes the check accept and refuse.

**Pass check**: a task's script that grades a run: exit 0 solved, 2 broken, any other exit or a timeout not solved (`run.grade`).

**Rows file**: a results file, one JSON row per run (`bench/rowfile.py`). A file that is not UTF-8, a line that is not a JSON object and a row with a bad field are refused with their file and line. A bad field is a `task` that is missing or not a string, or a `task_revision` that is not an integer.

**Saturated**: a class where an exact one-sided test at 5% can't tell `haiku-medium` from `defaults`, with 10 or more runs each (`analyze._quality`).

**Task revision**: the `revision` in a task's `task.json`, an integer, 0 or more, that every task has (`run.load_tasks` refuses a task without one), kept on each row as `task_revision`. Rows on an earlier revision are left out of the tables.

**Verdict**: the router against one baseline in one class, from paired per-task resampling (`analyze.sequential`): WIN, LOSE, "no difference shown", or "no verdict" when the runs can't support one (`analyze._refusal`).
