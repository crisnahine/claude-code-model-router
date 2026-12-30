<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="STRATEGY.md">Strategy</a> &nbsp;&middot;&nbsp; Next: <a href="SECURITY.md">Security</a></p>
<!-- End of page head. -->

# Glossary

What the project's own words mean, as these pages use them.

## The plugin

**Alias**: a model's short name: `haiku`, `sonnet`, `opus` or `fable`. The router mostly sends aliases, and Claude Code then picks the version.

**Book**: the record of one conversation that the router keeps: its switch, what Claude was told, the runs and the unchecked work.

**Brief**: the prompt of a call, in which Claude words the task for the agent.

**Built-in guard**: a part of Claude Code, not of this plugin. It loads where your organization manages Claude Code: with managed settings, a `managed-mcp.json` file, or just a Team or Enterprise login. It keeps some events from your mods ([more](SECURITY.md#which-part-runs)).

**Call**: one request to start an agent. An Agent call starts a subagent or a teammate, and a workflow script starts its own.

**Cap**: the `max_tier` option, the strongest model an agent may run on. The mod also holds [what runs beside agents](GUIDE.md#what-max_tier-holds-beside-agents) to it, such as their web searches.

**Check before a turn ends**: what Claude is asked for, once, when an agent changed code and no check has run on it since. The `verify_gate` option turns it off. The changelog calls it the Stop check.

**Clamp**: to replace a pick that isn't usable. The next stronger usable model takes its place, up to the session's own or the floor. Where there is none, the strongest usable one below does.

**Compaction**: Claude Code puts a summary in place of a long conversation, when you type `/compact` or when the context is nearly full. With `session_routing`, the next prompt can then [choose the model freely](GUIDE.md#session-routing) again.

**Exact ID**: a full model ID, such as `claude-opus-5-6`, in place of an alias.

**Family**: all versions of one model: Haiku, Sonnet, Opus or Fable. The options `max_tier` and `min_tier` call it a tier.

**Floor**: the `min_tier` option, the weakest model an agent may run on. A cap weaker than the floor wins.

**Fork**: an agent that starts with a copy of the conversation. It runs on the session's model, or on that of the agent that started it. A skill with `context: fork` starts an agent too.

**Guide**: the short text that says which model fits which work. Claude reads it under the list of agents, or in the descriptions of two tools where your organization manages Claude Code. It comes in a note instead in two cases: after it changed during a session, and where the settings hooks do the routing.

**Held**: kept inside a limit. A held effort is at most what `agent_effort` allows. A held value of a project's file is one the router didn't apply.

**HIPAA configuration**: how Anthropic sets up the account of an organization that works with health data. Claude Code then [loses the prompt cache](https://code.claude.com/docs/en/prompt-caching#changing-effort-level) with each new effort.

**Ladder**: the levels in order, each with its model and effort. The pane's look `ladder` draws the models as one, the strongest on top.

**Level**: a model with an effort: lookup, standard, complex, hardest or frontier. A rule can lift an agent to one.

**Limits**: the cap and the floor together. They hold agents, and not your session's own model. [Session routing](GUIDE.md#session-routing) stays inside them too, except that it can always use your session's own model.

**Look**: what the [pane](GUIDE.md#the-looks) draws over its list of agents, one of five. The option `look` sets it, and so does the button of that name.

**Mod**: plugin code that runs inside Claude Code. Model Router's mod does the whole job where Claude Code loads it.

**Model health**: what earlier runs showed of each model on the server they ran on: whether it was available, and whether Claude Code ran another one in its place.

**Override file**: `model-router.json`, in your `~/.claude` folder or in a project's `.claude` folder. It changes models, levels and rules. A project's `model-router.json` can only raise a call.

**Pane**: the view beside the chat with the models and the agents that ran on each. It opens with each session, and `/model-router view` opens or closes it.

**Pick**: the model a call runs on once your rules and limits are applied, and the effort where the router sets one.

**Pin**: a model set outside the call: in an agent's own file, or by an environment variable for many agents at once.

**Recommended setup**: a model, with the lowest effort for it, that suits a session that plans and delegates: Opus or Fable at `medium`, or Sonnet at `high`.

**Redo**: a call whose `description` starts with "Redo:". It runs on the session's own model where the run it repeats was on a weaker one, in a Fable session on Opus first. Else it gets more effort, or a stronger model that `max_tier` allows.

**Registry**: the models and levels the router knows, from `config/models.json` and the override files.

**Role agent**: one of the plugin's five agents: `scout`, `verifier`, `implementer`, `architect` and `reviewer`. Each has its own model.

**Routed around**, or resting: left out for a day, because two calls in a row failed on a model that isn't available to you, or Claude Code twice ran another one in its place. An overload doesn't count, and your session's model is never left out.

**Router**: the code that decides what a call runs on. The mod and the settings hooks share it.

**Rule**: an override file's entry for one agent: a `model`, a `level`, or `route: false` to leave the agent alone.

**Session routing**: what the option `session_routing` does. The mod then chooses the model of your own conversation by the work your prompts ask for, and never one above your session's. By default it does so only in the sessions that [`auto`](GUIDE.md#session-routing) is for.

**Session's model**: the model you chose for the session, which the main conversation runs on. With `session_routing` on the conversation can run on a weaker one, and this word still means yours.

**Settings hooks**: commands Claude Code runs at an event. They route the calls where the mod isn't loaded, and need Node.js for it.

**Shell guard**: the script that keeps to the limits where neither the mod nor Node.js runs, or where the router fails. It routes nothing. It refuses a call it can't tell is inside, and stops an agent that runs above the cap.

**Start note**: what the router adds for an agent as it starts. It opens with one sentence on clear instructions, unless the brief has that already. An agent of the type `general-purpose` or `claude` also reads what counts as a real check. Those two and `Plan` are asked to report what they assumed. A fork gets none, nor do the plugin's own five agents, which have the sentence in their files.

**Step guard**: the part of the mod that holds each request of a running agent to the limits, whatever started the agent. Where mods are blocked, a settings hook stops an agent outside them at its next tool call instead.

**Strength**: a model's place in the ranking, from Haiku at 1 to Fable at 4.

**Teammate**: an agent of an agent team, which works beside the main conversation. It keeps the model it starts on.

**Ultracode**: a [setting of Claude Code](https://code.claude.com/docs/en/model-config#choose-an-effort-level) with which Claude splits large work into workflows. While it is on, `prompt_effort` leaves every prompt at your session's effort.

**Unchecked work**: code an agent changed that no check has covered since, such as a test, a type check, a linter or a review.

**Unnamed call**: a call that names no model. It runs on the model in the agent's file, else on `CLAUDE_CODE_SUBAGENT_MODEL`, else on the session's, or on that of the agent that made the call. The variable alone doesn't move five built-in agents: Explore, which the router puts on Haiku, Plan, `web-fetch`, `claude-code-guide` and `statusline-setup`. Your `unnamed` setting can put a call on a cheaper model.

**Usable**: inside the limits, open in your model lists (`availableModels` and `deniedModels`), and not routed around.

**Workflow stage**: an agent that a workflow script starts.

## The longer round

Words of [BENCHMARKS.md](BENCHMARKS.md) and `bench/analyze.py`.

**Baseline**: a way of running Claude Code without the router, in `bench/configs.json`: `defaults-plain` (no plugin, the task alone) and `defaults` (no plugin, told to delegate, subagents on the session model). A configuration that forces one model on every agent, such as `haiku-medium`, is a control: it is read the same way but decides nothing.

**Broken run**: a run whose pass check broke, by exiting 2 or failing to start (`run.grade`). It is left out of the tables and counted in a note.

**Cost per solved task**: a configuration's total spend divided by its solved runs.

**Known answers**: the `right/` and `wrong/` answers beside a task's pass check, which a test makes the check accept and refuse.

**Pass check**: a task's script that grades a run: exit 0 solved, 2 broken, any other exit or a timeout not solved (`run.grade`).

**Round**: a set of benchmark runs, read by a rule that was fixed before the first paid run.

**Rows file**: a results file, one JSON row per run (`bench/rowfile.py`). A line that is not JSON and a row of another format are refused with their file and line. `analyze.py` also refuses a row without its run, config, pass or cost, a cost that is not a finite number, and a second row of one run.

**Saturated**: a class where an exact one-sided test at 5% can't tell `haiku-medium` from `defaults`, with 10 or more runs each (`analyze._quality`).

**Task revision**: the `revision` in a task's `task.json`, an integer, 0 or more, that every task has (`run.load_tasks` refuses a task without one), kept on each row as `task_revision`. Rows on an earlier revision are left out of the tables.

**Verdict**: the router against one baseline, in one class or over all tasks, from tests on the pass rate and the cost at fixed numbers of runs (`analyze.sequential`). It is WIN, LOSE, "no difference shown", or "no verdict" when the runs can't support one (`analyze._refusal`).
