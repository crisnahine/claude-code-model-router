# Model Router

A plugin for Claude Code that makes the main session hand work to agents and keeps each agent's model and effort within the limits you set.

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badge-version.svg" height="28" alt="version 0.2.8"></a>
  <a href="#requirements"><img src="docs/assets/badge-claude-code.svg" height="28" alt="Claude Code 2.1.329 or later"></a>
  <a href="#requirements"><img src="docs/assets/badge-python.svg" height="28" alt="Python 3.9 or later"></a>
  <a href="CONTRIBUTING.md"><img src="docs/assets/badge-dependencies.svg" height="28" alt="dependencies: none, standard library only"></a>
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" height="28" alt="license: Apache-2.0"></a>
  <a href="https://discord.gg/6rmDEdFKr"><img src="docs/assets/badge-discord.svg" height="28" alt="Discord: join the chat"></a>
</p>

Model Router routes the Agent calls Claude makes: it holds the `model` and `effort` each call names to your limits, fills in what a call leaves out, routes around a model that fails, and runs a call marked "Redo:" one step higher. With `delegation` at `strict` (the default) or `on`, a session starts with no note from it, and it adds nothing to any tool's description. Where its mod runs, once the main conversation's own tool calls in a turn have moved 100,000 characters with no agent started (200,000 once one of them has edited a file or run code), Claude gets a note that this session coordinates and agents do the work, with a short table: Haiku at `medium` for finding and reading, Haiku at `high` for writing and fixing to a brief that settles the approach, and the strongest model an agent's first run gets at `high` for work with an open approach or no check to run, such as a design, a review or a rewrite. From an Opus or Fable session a first run goes no higher than the strongest model under the session's (Sonnet from Opus, Opus from Fable) unless your own settings, rules or prompt ask for more, and a redo climbs from there. A Sonnet session's calls run as named, up to Sonnet. The note also says an agent's report is a claim: work no check ran on gets a review by a second agent before it counts. Under `strict` the next work call is then refused until an agent starts. Below that line the plugin doesn't push the session to hand work off: it only routes the agents the session starts on its own. Past it, a hand-off is asked for with `on` and required with `strict`.

That is `delegation` at `strict`, the default. In a short session that starts no agent the plugin tells the session nothing. The first Agent or Workflow call the session makes on its own brings the table with its result, so that first call runs on the router's default where it names no model. The first-run line is measured only for Opus sessions, and from an Opus session the plugin's own agents and a call naming Opus run on Sonnet first, until a redo or your "use opus" sentence brings Opus back. The note arrives late by design, so a session that would have gained from an early hand-off does not get one, and a session that has edited or run code is given twice the room, which gives up the review a hand-off at the lower line would have prompted. Set `delegation` to `on` for the note, once per session, without the refusal, or to `off` for neither. A session that never gets the note (`delegation` off, `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, or a session that runs as an agent) starts with the table and the sentence that an agent knows only what its brief says.

Model Router is an independent project, not made or endorsed by Anthropic.

## Install

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

From a shell, `claude plugin install` takes the same arguments. `claude plugin update model-router@claude-code-model-router` updates it. The [guide](docs/GUIDE.md#install-update-and-uninstall) covers scopes and uninstalling.

## Requirements

Claude Code 2.1.329 or later, `sh`, and Python 3.9 or later as `python3` or `python` on your `PATH`. Without Python the hooks do nothing, and the mod only holds a model a call names to `max_tier` and `min_tier`.

## How a call's model is chosen

A model named on the call comes first, unless `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` pins every subagent's model. Then come a per-agent rule, the agent's own `model` (`inherit` means the parent's), `CLAUDE_CODE_SUBAGENT_MODEL`, and last a level from the agent's tools: `lookup` for one that can't edit, write or run commands, else `standard`. Unless an environment variable set it, Model Router holds the model to your cap, your floor and the usable models, raises it to a rule's `level`, and gives it that level's effort when nothing sets one. A call left on its parent's model gets no effort. The [guide](docs/GUIDE.md#who-decides-the-model) has the full order and [the levels](docs/GUIDE.md#the-ladder).

## Redo

Claude marks a redo by starting the call's `description` with "Redo:". It climbs from the latest run of the same agent and description that finished in this session in the last 30 minutes, else from what the call would run at unmarked: one effort step up while that run was below `high`, else the next stronger usable model, started one effort level below that run and never below `medium`, else one more effort step. A redo that names more than that run runs as named. When `availableModels` and `deniedModels` close the model its step lands on, it runs on the strongest usable model at or under that one, or, when there is none or it is no stronger than the run it redoes, on the weakest usable model above that run inside a known bound; with neither, it runs on the session's model when no bound is known and neither the agent nor `CLAUDE_CODE_SUBAGENT_MODEL` names an open model, and is refused otherwise. Workflow stages are never redone.

## The check before a turn ends

When Claude or a subagent changed a project file with Edit, Write or NotebookEdit and no test runner, linter or type checker ran since, the `Stop` hook asks Claude once to run the work's own check. A project file an agent's shell changed counts as an edit too, and so does one Claude itself wrote through a shell heredoc or, in PowerShell, a here-string. When an agent made the change, the ask says its report is the only word on the work, and for work with no check to run (a document, an analysis, code no test covers) it asks for a review by `model-router:reviewer`. An agent whose name says it reviews, such as `model-router:reviewer`, counts as the check when it read files after a message from the main conversation that came after the edit: its brief, or a message sent on to it later. It never asks while background work runs.

When an agent's shell command changed a project file, the plugin tells the main session which files, beside the agent's report when it comes back. A helper that rewrites a page as a side effect then shows to the main session even when the report leaves it out, and the agent isn't sent back to write its report again. When an agent's work comes back and no check has run on it, the plugin says so beside the result, so the check or the review starts before Claude writes its closing reply.

## In a session

Where its mod runs and a person is at the prompt, a line under the prompt shows the state, such as `auto · mod · cap opus · 14 calls · 5 changed · 2 redos`: the routing mode, the path that routed the latest call, the cap, the floor (`floor sonnet`, when set), and this session's subagent calls, changes and redos.

When such a session starts below the setups Model Router recommends for the main session (Opus or Fable at `medium` effort or higher, Sonnet at `high` or higher), it asks once, before your first prompt, which model and then which effort to run on, or to stay. A pick runs Claude Code's `/model` and `/effort`, which Claude Code keeps as your default for new sessions (`max` lasts this session only). It never asks once the conversation has a prompt in it.

## Options

In `/config`:

- `routing_mode`: `auto` (default), or `off` to leave every call as it is, with no delegation note, no check before a turn ends and no session check.
- `max_tier`: `none` (default), `haiku`, `sonnet`, `opus` or `fable`, the strongest model a subagent may run on.
- `min_tier`: `none` (default), `sonnet`, `opus` or `fable`, the weakest model a subagent may run on. A weaker one is raised to it, at the same level and effort. A `max_tier` weaker than `min_tier` wins.
- `verify_gate`: `true` (default) or `false`, the check before a turn ends, the lines about unchecked work and files an agent's shell changed, and the start note on real checks for `general-purpose` agents.
- `session_check`: `ask` (default) or `off`, the question at session start.
- `delegation`: `strict` (default), `on` or `off`: whether the main session gets the delegation note once it has done a lot of work itself, and under `strict` a refusal after it until an agent starts ([delegation](docs/GUIDE.md#delegation)).

Per-agent rules go in `~/.claude/model-router.json`, or in a project's `.claude/model-router.json`, which can only raise ([rules files](docs/GUIDE.md#rules-files)).

## Commands

- `/model-router [on | off | check on | check off]`: the status line, the session's model and effort, and how to switch. `on` and `off` switch routing for this session only; `check on` and `check off` set `session_check`. It answers with no model turn.
- `/model-router:route [task]`: which model and effort fit a task, and what a call would run on.
- `/model-router:models [reset]`: which models are in use, capped, below your floor, blocked or routed around. `reset` clears what it learned about them.
- `/model-router:usage [days]`: calls per agent with levels and models, redos, tokens per model and Claude Code's cost estimate per subagent (default 7 days).

Its five agents are `model-router:scout` and `verifier` on Haiku at `medium`, `implementer` on Haiku at `high`, and `architect` and `reviewer` on Opus at `high`.

## What it stores

Its state is in the plugin's data folder, readable only by you on macOS and Linux. The ledger keeps what each call ran on and why, and each subagent's tokens and cost estimate, for 30 days and at most 4 MiB. It stores no prompt, brief or description, and makes no network call of its own.

## What it can't do

- It never changes the main conversation's model or effort on its own, and never changes which agent a call runs.
- It leaves forks alone, and an agent whose definition it can't find unless the call or your rule names a model.
- A cloned repository's `.claude/model-router.json` can raise its agents up to your `max_tier`, and can't leave one below your `min_tier`.
- It retries no failed call. After two model errors on a model, or two runs on another model, it routes around that model for a day.
- Each hook starts Python ([performance](docs/PERFORMANCE.md)).
- Without its mod, a `PreToolUse` hook routes Agent calls, and there is no workflow routing, token count, cost estimate, status line, `/model-router` or session check.

## Benchmark

A judged round on 2026-11-25 ran 16 fixed tasks headless from `bench/`, 5 times each, under three setups, with Model Router at version 0.2.0 (tag `v0.2.0`). Each task's own check grades a run. The table counts 14 of them: `migrate-ledger-v3` and `impl-merge-customers` have changed since, so their runs are left out. Cost is Claude Code's list-price estimate per solved task. Every prompt tells the session to delegate, so the defaults were told to delegate too. This build ran its `complex` level on Sonnet at `high`, and the shipped build runs it on Opus, so the costs below are for 0.2.0 and the shipped build shows no cost difference where that level runs. With `delegation` off, the plugin started no agent in 10 runs on five quick tasks with an Opus session and cost 13% more per run at the median than a stock session on the same tasks (20 runs, [the rounds](docs/BENCHMARKS.md#decision-rounds)).

| Session on Opus, 70 runs per setup | Solved | Cost per solved task |
| :- | :- | :- |
| Model Router | 70 of 70 | $0.1915 |
| Claude Code's defaults (subagents on the session model) | 70 of 70 | $0.3503 |
| Every subagent forced onto Haiku at `high` | 69 of 70 | $0.1380 |

Against the defaults the benchmark's rule, fixed before the runs, shows no difference, so this page makes no cost claim against them: the pass-rate interval, 10 points behind to 9 ahead, reaches the rule's 10-point margin. These tasks can't tell a cheap model from a strong one, so no result here says anything about quality. Model Router was slower: on Opus a run took 122 s of wall time on average, against 77 s for the defaults.

Against all-Haiku the verdict is no difference shown, though the plugin costs more: $0.0302 to $0.0858 more per solved task (95% interval), and more per run on all 14 tasks. Its pass-rate interval, 9 points behind to 11 ahead, is too wide for the rule to call that a loss, so the rule's label for this comparison is "no difference shown". As measured, all-Haiku cost less per solved task and solved one fewer run. What the plugin's complex level and its redo step add over all-Haiku is still unmeasured.

A smaller batch on a Fable session (3 tasks, 15 runs per setup) shows no difference against either baseline. In its defaults setup the `Explore` agent ran on Opus, not the session model, for 22% of that setup's cost. Its figures are reported as measured, with no claim: Model Router solved 14 of 15 at $0.3340 per solved task, the defaults 13 of 15 at $0.7732, and all-Haiku 15 of 15 at $0.3093.

[docs/BENCHMARKS.md](docs/BENCHMARKS.md) has every table, the method and the limits, and the raw rows are in [`bench/results/`](bench/results/). The 255 runs were paid with an API key.

## Documentation

[Guide](docs/GUIDE.md), [questions](docs/FAQ.md), [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [performance](docs/PERFORMANCE.md), [Claude Code docs](docs/CLAUDE_CODE_DOCS.md), [changelog](CHANGELOG.md), [contributing](CONTRIBUTING.md), and [every page](docs/README.md). Bugs: [GitHub issues](https://github.com/crisnahine/claude-code-model-router/issues).

## License

Apache-2.0. See [LICENSE](LICENSE). Copyright 2026 Cris Nahine.
