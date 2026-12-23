# Model Router

A plugin for Claude Code that makes the main session hand work to agents and keeps each agent's model and effort within the limits you set.

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badge-version.svg" height="28" alt="version 0.2.9"></a>
  <a href="#requirements"><img src="docs/assets/badge-claude-code.svg" height="28" alt="Claude Code 2.1.354 or later"></a>
  <a href="#requirements"><img src="docs/assets/badge-python.svg" height="28" alt="Python 3.9 or later"></a>
  <a href="CONTRIBUTING.md"><img src="docs/assets/badge-dependencies.svg" height="28" alt="dependencies: none, standard library only"></a>
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" height="28" alt="license: Apache-2.0"></a>
  <a href="https://discord.gg/6rmDEdFKr"><img src="docs/assets/badge-discord.svg" height="28" alt="Discord: join the chat"></a>
</p>

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

By default (`delegation` at `strict`), once a turn's work passes about 100,000 counted characters (200,000 once a call has edited or run something), the main session's Read, Grep, Glob, Edit, Write, NotebookEdit, Bash, PowerShell, WebFetch and WebSearch calls are refused until it starts an agent. The refusal needs the plugin's mod. It ends when an agent starts, a new turn begins, an Agent call fails or 5 rounds of refusals pass, and it never applies with `routing_mode` at `off` or `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` set. To stop it, set `delegation` to `on` (the delegation note, once per session, with no refusal) or to `off` (neither) in `/config`. The [guide](docs/GUIDE.md#delegation) has the refusal's text and the counting.

Model Router routes the Agent calls Claude makes: it holds the `model` and `effort` each call names to your limits, fills in what a call leaves out, routes around a model that fails, and runs a call marked "Redo:" one step higher. With `delegation` at `strict` (the default) or `on`, a session starts with no note from it, and it adds nothing to any tool's description. Where its mod runs, Claude gets a note once the main conversation's own tool calls in a turn have moved 100,000 characters with no agent started (200,000 once one of them has edited a file or run code). The note says this session coordinates and agents do the work, with a short table. Haiku at `medium` finds and reads, and Sonnet at `medium` writes and fixes to a brief that settles the approach. Opus at `high`, held to what a call that names a model gets, takes work with an open approach or no check to run, such as a design, a review or a rewrite. From an Opus or Fable session a first run that names no model goes no higher than the strongest model under the session's (Sonnet from Opus, Opus from Fable). Your own settings, rules or prompt can ask for more, and a redo climbs from there. A Sonnet session's calls run as named, up to Sonnet. The note also says an agent's report is a claim: work no check ran on gets a review by a second agent before it counts. Below that line the plugin doesn't push the session to hand work off: it only routes the agents the session starts on its own. Past it, a hand-off is asked for with `on` and required with `strict`.

That is `delegation` at `strict`, the default. In a short session that starts no agent the plugin tells the session nothing. The first Agent or Workflow call the session makes on its own brings the table with its result, so that first call runs on the router's default where it names no model. From an Opus session a project's agent that names Opus and a call that names no model, except to `architect` or `reviewer`, run on Sonnet first, until a redo or your "use opus" sentence brings Opus back. The note arrives late by design, so a session that would have gained from an early hand-off does not get one, and a session that has edited or run code is given twice the room, which gives up the review a hand-off at the lower line would have prompted. A session that never gets the note (`delegation` off, `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, or a session that runs as an agent) starts with the table and the sentence that an agent knows only what its brief says.

Model Router is an independent project, not made or endorsed by Anthropic.

## Install

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

From a shell, `claude plugin install` takes the same arguments. `claude plugin update model-router@claude-code-model-router` updates it. The [guide](docs/GUIDE.md#install-update-and-uninstall) covers scopes and uninstalling.

## Requirements

Claude Code 2.1.354 or later, `sh` and Python 3.9 or later as `python3` or `python`, all on your `PATH`. On Windows `sh` comes with Git for Windows. Without `sh` the hooks do nothing, and the mod runs the runtime with the first of `python3`, `python` and `py -3` that starts, so it still routes. Without Python they do nothing either, except that while `max_tier` or `min_tier` is set a call that starts an agent or a skill is refused, with a line that says why. The launcher reads the variables a hook sees and a file Python keeps from your own options, since a project's settings `env` block can set those variables. Where the two disagree it refuses the call, with a line that says how to fix it. The same check decides whether a check on an agent, a skill or a prompt gets the 6-second deadline. Before that file exists, a project that names a Model Router option in its settings gets the call refused under any value. Without Python, the mod still holds a model a call names to `max_tier` and `min_tier`. Model Router supports Claude Code 2.1.355 and 2.1.354, the two newest releases when this version's checks began. This version's automated checks also pass on 2.1.354, which brought Opus 5.6 and Sonnet 5.6. Check yours with `claude --version`. The native installer's default channel serves the newest release. npm's `latest` tag and the `stable` channel can lag behind it, so with npm install `@anthropic-ai/claude-code@next`.

## How a call's model is chosen

A model named on the call comes first, unless `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` pins every subagent's model. Then come a per-agent rule, the agent's own `model` (`inherit` means the parent's), `CLAUDE_CODE_SUBAGENT_MODEL`, and last a level from the agent's tools: `lookup` for one that can't edit, write or run commands, else `standard`. The built-in Explore and Plan get `lookup` too. A `memory` field counts as Write and Edit. Model Router holds the model to your cap, your floor and the usable models. A model `CLAUDE_CODE_SUBAGENT_MODEL` sets is moved inside them, whoever sets it. An agent `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` or `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` would run outside them is refused, unless your organization's managed settings set that variable. It raises the model to a rule's `level` unless `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` or `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` pins it, and gives it that level's effort when nothing sets one. A call left on its parent's model gets no effort. The [guide](docs/GUIDE.md#who-decides-the-model) has the full order and [the levels](docs/GUIDE.md#the-ladder).

## Redo

Claude marks a redo by starting the call's `description` with "Redo:". It climbs from the latest run of the same agent and description that finished in this session in the last 30 minutes, else from what the call would run at unmarked: one effort step up while that run was below `high`, else the next stronger usable model, started one effort level below that run and never below `medium`, else one more effort step. A redo that names more than that run runs as named. When `availableModels` and `deniedModels` close the model its step lands on, it runs on the strongest usable model at or under that one, or, when there is none or it is no stronger than the run it redoes, on the weakest usable model above that run inside a known bound; with neither, it runs on the session's model when no bound is known and Claude Code would run it there with no model, and is refused otherwise. Workflow stages are never redone.

## The check before a turn ends

When a subagent changed a project file, by a file tool or its shell, and no test runner, linter or type checker ran afterwards, the `Stop` hook asks Claude once to run the work's own check. The session's own edits bring no ask, so a session that starts no agent ends its turns as it does without the plugin. The ask says the agent's report is the only word on the work, and for work with no check to run (a document, an analysis, code no test covers) it asks for a review by `model-router:reviewer`. An agent whose name says it reviews, such as `model-router:reviewer`, counts as the check when it read files after a message from the main conversation that came after the edit: its brief, or a message sent on to it later. It stays quiet while any background task runs but a shell or monitor task, which does not hold it.

When an agent's shell command changed a project file or folder, the plugin tells the main session which files or folders, beside the agent's report when it comes back. A helper that rewrites a page as a side effect then shows to the main session even when the report leaves it out, and the agent isn't sent back to write its report again. When an agent's work comes back and no check has run on it, the plugin says so beside the result, so the check or the review starts before Claude writes its closing reply.

## In a session

Where its mod runs and a person is at the prompt, a line under the prompt shows the state, such as `auto · mod · cap opus · 14 calls · 5 changed · 2 redos`: the routing mode, the path that routed the latest call, the cap, the floor (`floor sonnet`, when set), and this session's subagent calls, changes and redos.

When such a session starts below the setups Model Router recommends for the main session (Opus or Fable at `medium` effort or higher, Sonnet at `high` or higher), it asks once, before your first prompt, which model and then which effort to run on, or to stay. A pick runs Claude Code's `/model` and `/effort`, which Claude Code keeps as your default for new sessions (`max` lasts this session only). It never asks once the conversation has a prompt in it.

## Options

In `/config`, or in VS Code with the **Configure options** gear icon on the plugin's row in `/plugins`:

- `routing_mode`: `auto` (default), or `off` to leave every call as it is, with no delegation note, no check before a turn ends and no session check.
- `max_tier`: `none` (default), `haiku`, `sonnet`, `opus` or `fable`, the strongest model a subagent may run on.
- `min_tier`: `none` (default), `sonnet`, `opus` or `fable`, the weakest model a subagent may run on. A weaker one is raised to it, at the same level and effort. A `max_tier` weaker than `min_tier` wins.
- `verify_gate`: `true` (default) or `false`, the check before a turn ends, the lines about unchecked work and files an agent's shell changed, and the start note on real checks for `general-purpose` agents.
- `session_check`: `ask` (default) or `off`, the question at session start.
- `delegation`: `strict` (default), `on` or `off`: whether the main session gets the delegation note once it has done a lot of work itself, and under `strict` a refusal after it until an agent starts ([delegation](docs/GUIDE.md#delegation)).
- `session_family`: `none` (default), `haiku`, `sonnet`, `opus` or `fable`, the family of your session's model when its name is a gateway or cloud ID Model Router can't place.

Per-agent rules go in `~/.claude/model-router.json`, or in a project's `.claude/model-router.json`, which can only raise ([rules files](docs/GUIDE.md#rules-files)).

## Commands

- `/model-router [on | off | check on | check off | view]`: the status line, the session's model and effort, and how to switch. `on` and `off` switch routing for this session only; `check on` and `check off` set `session_check`; `view` closes or opens the [routing pane](docs/GUIDE.md#the-routing-pane). It answers with no model turn.
- `/model-router:route [task]`: which model and effort fit a task, and what a call would run on.
- `/model-router:models [reset]`: which models are in use, capped, below your floor, blocked or routed around. `reset` clears what it learned about them.
- `/model-router:usage [days]`: calls per agent with levels and models, redos, tokens per model and Claude Code's cost estimate per subagent (default 7 days).

## See the routing

A line under each Agent call says which model it runs on, which one the router moved it from and why, and once it has run, for how long and at what cost:

```text
⏺ Agent(check the exports)
  ▃ Sonnet 5.6 · from Opus: everyday work · medium effort · 7s · $0.040 est.
```

A pane opens when a session with a person at the prompt starts, unless you closed it. In a narrow terminal it waits until you widen it or run `/model-router view`, which closes the pane or opens it again ([guide](docs/GUIDE.md#the-routing-pane)). It draws the models as a ladder, with a mark for each agent on the one it ran on. Under it are the agents, what they cost by Claude Code's own estimate, and how near Claude is to having to hand work to an agent:

```text
▁▃▅▇ Model Router                                       routing on
This session: ▅ Opus 5.6, medium effort

▇ Fable   ─────────────────────────────────────────────
▅ Opus    ───────────┬─────────────────────────────────
▃ Sonnet  ───────✓───✓─────────────────────────────────  2  $0.079
▁ Haiku   ───✓─────────────────────────────────────────  1  $0.002

3 done                                                 $0.081 est.

✓ check the exports                                   7s    $0.040
  ▃ Sonnet 5.6 · from Opus: everyday work · medium effort

✓ count the TODO comments                             7s    $0.040
  ▃ Sonnet 5.6 · Claude picked it · medium effort

✓ find the source files                               7s    $0.002
  ▁ Haiku 5.5 · finding and reading · medium effort

Claude's own work  ━━━━━━━─────────  46% of the hand-off limit
Costs are Claude Code's own estimates.

o: turn routing off   x: close
```

The desktop app, VS Code and the phone get the same facts as a drawn map, cards and buttons. Each family has one color and one mark, with its name beside them. [The guide](docs/GUIDE.md#in-a-session) says what each part shows.

Its five agents are `model-router:scout` and `verifier` on Haiku at `medium`, `implementer` at the standard level, Sonnet at `medium` as shipped, and `architect` and `reviewer` on Opus at `high`, which start on Opus from an Opus session.

## What it stores

Its state is in the plugin's data folder, readable only by you on macOS and Linux. The ledger keeps what each call ran on and why, and each subagent's tokens and cost estimate, for 30 days and at most 4 MiB. It stores no prompt, brief or description, and makes no network call of its own.

## What it can't do

- It never changes the main conversation's model or effort on its own, and never changes which agent a call runs.
- Whenever its Python runtime answers and a cap, a floor or the session's model is known, Model Router names a model on every subagent call that names none, a fork included, so the cap holds whatever an agent file says. A true fork still runs on its conversation's model, whatever `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` says. So under a cap or a floor the settings hook (one of the plain Claude Code hooks in `hooks/hooks.json`, which run without the mod) refuses it where that model is outside both. Where the mod runs, its step guard sends the requests of the fork's turns on a model inside them. A file named `fork` in the project or your own folder runs in its place as that agent. A resumed agent keeps the model its first run had. For an Agent call, agents from managed settings, `--agents`, `--add-dir` and `--plugin-dir` aren't discovered, so they get the router's pick for an agent with no model. An agent file it can't read with confidence, a project agents folder it can't scan to the end, and one agent name in two files, or with different models in two project folders, get the router's pick for an agent with no model.
- A skill with `context: fork` starts a subagent that no Agent call names a model for, so a hook on the `Skill` tool refuses the call where that subagent would run outside `max_tier` or `min_tier`. It reads the skill in your project's folders, your own, plugins and, under a cap or a floor, the skills synced from claude.ai. A skill you type as `/name` reaches a hook of its own, which blocks it where it forks outside your limits. A fork you start with `/subtask` or `/fork` isn't checked. A repository too large to search gets a skill or command refused under a floor, or under a cap where the mod isn't running. Two still run where the search read every skills folder outside the repository's nested ones. One is a skill whose folder or command file has exactly its name in your own folder, an `--add-dir` folder, or the folder you started Claude Code in or any above it up to the repository root. The other is a name such as `plugin:skill`, with a character other than a space right after a colon, since Claude Code offers no nested skill whose own folder name or `name` has one. Where the mod doesn't run, a cap or a floor also refuses a skill in a nested folder, or in a folder a `/cd` passed, since Claude Code keeps running a copy it loaded there after it changes or goes. One still runs where the session's transcript dates the copy Claude Code loaded and the file hasn't changed since, outside Windows. With no limit, a project's fork skill whose model runs above the session's is refused, nested or not, unless your own skill of that name runs in its place. A copy Claude Code hasn't read yet holds nothing. A project fork outside the nested folders is also judged as the copy Claude Code may still run, so one just made inline or removed can still be refused. That lasts up to 10 seconds in the start folder or a main checkout's skills. A skill there that another program changed waits those 10 seconds, forked or not, since a copy in between may have forked. That refusal tells Claude to wait about 10 seconds and call the skill again, so a `-p` run goes on, and the retry gets the answer for the copy Claude Code has read by then. A file whose modified time is ahead of the clock, as an unzip or `rsync -a` can leave it, counts from when it was written. One there when Claude Code started counts as unchanged. Where a later one's own time can't be read, as on Windows, the refusal asks for a restart. A file that still changes 10 seconds after its second wait gets the same line, so Claude can't loop on the wait. Elsewhere, a fork changed since the start is refused until a restart, whatever its model. Claude Code keeps running a nested copy it loaded, so one lowered, removed or renamed after its load may still run on the model that copy named, until Claude Code restarts. The hook judges each call by the file, but once it refused a nested file, it refuses that skill again after the file changes, goes or is renamed, and says to restart Claude Code. Under a cap or a floor without the mod, a name a start copy holds runs only where the hook can rule out each way Claude Code may leave that copy unoffered. The guide lists them, such as a link, a `paths` key or a Windows session. Claude Code's own commands typed as `/name` run too, but `/code-review`, its one bundled fork, is held to the limits. With no Python, a call that starts an agent or a skill is refused under a cap or a floor, and a typed skill runs as written. Under a cap or a floor, a check on an agent, a skill or a prompt that hasn't finished in 6 seconds is refused or blocked. A project settings file nested too deeply for Python's JSON parser refuses every agent until you fix the file, with or without a limit, since Claude Code applies it and the hook can't read it. It refuses a fork skill too: any under a limit, and with no limit one from the project. A file that isn't JSON (comments, a trailing comma), a file over 2 MiB and UTF-16 text with no byte order mark count as no settings, as Claude Code ignores them. A UTF-8 or UTF-16 little endian file with a byte order mark is read. A session start notice names a project's `fallbackModel` chain, `advisorModel` or `CLAUDE_CODE_WEB_SEARCH_MODEL` that holds a model above `max_tier`, and a line tells the main session when an agent ran on a model outside your limits. Where the mod runs, a step guard holds the requests of a subagent's own turns to `max_tier` and `min_tier`. That covers a fork, a forked skill, a workflow stage and a model Claude Code moved the agent to after a failure. The known exceptions are a WebSearch request and the requests that compact a fork's conversation. It runs on `CLAUDE_CODE_WEB_SEARCH_MODEL` where that is set, and the session start notice covers a project's value above `max_tier`. It leaves a pane teammate or a `claude --agent` session, whose requests carry no agent id.
- A project's `.claude/settings.json` can turn the plugin off with `disableAllHooks` or its `enabledPlugins` entry, which nothing in the plugin can see. `claude --settings '{"disableAllHooks": false}'` turns it back on for a session, and `claude --settings '{"enabledPlugins": {"model-router@claude-code-model-router": true}}'` does where the entry is `false` ([security](docs/SECURITY.md)).
- A cloned repository's `.claude/model-router.json` can raise its agents up to your `max_tier`, and can't leave one below your `min_tier`.
- It retries no failed call. After two model errors on a model, or two runs on another model, it routes around that model for a day.
- Each hook starts Python ([performance](docs/PERFORMANCE.md)).
- Without its mod, a `PreToolUse` hook routes Agent calls, and there is no workflow routing, token count, cost estimate, status line, routing line, routing pane, `/model-router` or session check.

## Benchmark

`bench/` runs fixed tasks headless through Claude Code and grades each run with the task's own check. The published round asks one question: does an Opus session whose subagents Model Router sends to cheaper models solve tasks as well as one whose subagents all run on Opus, for less?

It ran 24 tasks 4 times under each of 5 setups, 480 runs, on 2026-12-17 and 2026-12-18 with Claude Code 2.1.351. Every session ran on Opus (`--model opus`, which ran as `claude-opus-5-5`) and was told to hand the work to subagents. The runs loaded the plugin at commit `7fd1f317`, which holds 0.2.9's routing while its `plugin.json` still read 0.2.8.5. The commits after it, before the 0.2.9 tag, fix the limit checks, which no run here set, and a few rare cases in the Stop check and the launcher. A login token paid, so the dollars are Claude Code's list-price estimates, not money billed.

| Setup, 96 runs each | Solved | Cost per solved task | Cost, all runs | Wall time, all runs |
| :- | :- | :- | :- | :- |
| Model Router (`plugin`) | 93 of 96 | $1.3423 | $124.84 | 44,255 s |
| Model Router with first runs held under Opus (`plugin-held`) | 91 of 96 | $0.8961 | $81.54 | 33,571 s |
| Claude Code's defaults, subagents on Opus (`defaults`) | 92 of 96 | $1.5359 | $141.31 | 35,608 s |
| Every subagent on Sonnet at `medium` (`sonnet-medium`) | 89 of 96 | $0.7438 | $66.20 | 25,858 s |
| Every subagent on Haiku at `medium` (`haiku-medium`) | 90 of 96 | $0.4576 | $41.18 | 48,857 s |

As it ships, Model Router cost 0.88 times what Claude Code's defaults cost and took 1.24 times the wall time, solving 93 of 96 against 92. A wakeup is Claude Code's `ScheduleWakeup` tool, which resumes the session later. Without the time some runs sat waiting on a wakeup they had set, it took 0.97 times the wall time. Neither the 1.24 nor the 0.97 total is beyond noise. Comparing each task's median run, it was slower on 13 of the 24 tasks (14 without the waits), and the median task ratio was 1.09 (1.22 without), also within noise. One task moves that median: leaving any one task out moves the 1.09 to between 1.03 and 1.15, and the 1.22 to between 1.15 and 1.29. The runs that waited set a `ScheduleWakeup` while their agents worked, answered, and sat idle until it fired or the time limit came. It had 12 runs sit on a wakeup against 4 for the defaults. Its runs cancelled none of the wakeups they set, while `plugin-held` runs cancelled 5 of 11, so in headless use (`claude -p`) that wait may be part of its wall time. That pattern was found after the fact, so it is only a hint. The benchmark's rule shows no difference. Paired by task, a run cost 0.88 times the defaults', within the rule's bound, and the pass rate runs from 8 points behind to 9 ahead (95% interval).

`plugin-held` is the same router with a patch that holds every first run under the session's model, so a call that names Opus, and the plugin's reviewer and architect, run no higher than Sonnet. It cost 0.58 times what the defaults cost and solved 91 of 96 against 92. It took 0.94 times the wall time, and 0.85 times without the wakeup waits, both within noise. A typical task took about the same time (median task ratio 1.00, and 1.01 without the waits). Paired by task, a run cost 0.60 times the defaults', a gap beyond noise, and the pass rate runs from 10 points behind to 8 ahead (95% interval). The rule gives it no WIN, since at its own bound the pass rate could be 15 points behind, past its 10-point margin. It is a patched build that runs only in the benchmark.

As Model Router ships, a call that names Opus and the plugin's reviewer and architect run on Opus. On the 5 tasks of the page's `security-review` class, `plugin` solved 19 of 20 runs, the defaults 18 and `plugin-held` 16. The rule shows no difference in pass rate for either router, for `plugin-held` by a futility stop. There `plugin` cost 1.22 times what the defaults cost per run, paired by task, a rise beyond noise.

The tasks mostly don't tell models apart. With every subagent on Haiku, 90 of 96 runs were solved, against 92 under the defaults, and the page finds no task that splits the two. Of its 9 rows, 6 are saturated and the other 3 have too few runs to say, so an equal pass rate here says little about quality. Batches overlapped on one machine and shared the account's prompt cache and rate limits, so wall times are rough.

[docs/BENCHMARKS.md](docs/BENCHMARKS.md) has every table, the method and the limits, and the raw rows are in [`bench/results/`](bench/results/).

## Documentation

[Guide](docs/GUIDE.md), [questions](docs/FAQ.md), [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [performance](docs/PERFORMANCE.md), [Claude Code docs](docs/CLAUDE_CODE_DOCS.md), [changelog](CHANGELOG.md), [contributing](CONTRIBUTING.md), and [every page](docs/README.md). Bugs: [GitHub issues](https://github.com/crisnahine/claude-code-model-router/issues).

## License

Apache-2.0. See [LICENSE](LICENSE). Copyright 2026 Cris Nahine.
