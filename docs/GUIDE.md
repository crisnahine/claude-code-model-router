<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Next: <a href="FAQ.md">Questions</a></p>
<!-- End of page head. -->

# Guide

When Claude starts an agent, Model Router checks which model and effort the agent gets. It fills in what the call leaves out and keeps the agent inside the limits you set.

- New here: [install it](#install-update-and-uninstall), then read [your first session](#your-first-session).
- Change something: [Configuration](#configuration) lists the settings by task.
- Something looks wrong: [Fix a surprise](#fix-a-surprise).
- The rules in full: from [In a session](#in-a-session) on. The [glossary](GLOSSARY.md) explains the words, and [ARCHITECTURE.md](ARCHITECTURE.md) how it works inside.

## Install, update and uninstall

You need:

- Claude Code 2.1.354 or later. `claude --version` shows yours, and `claude update` updates it.
- `sh` on your `PATH`. macOS and Linux have it, and on Windows it comes with Git for Windows.
- Node.js 18 or later on your `PATH`, only where your organization [blocks mods](#where-mods-are-blocked).

Model Router supports Claude Code 2.1.355 and 2.1.354, the two newest releases when this version's checks began. npm's `latest` tag can lag behind, so with npm install `@anthropic-ai/claude-code@next`.

To install it for your user, type this in Claude Code:

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

The rest runs in your shell:

| To | Run |
| :- | :- |
| Install it for one project | `claude plugin install model-router --marketplace crisnahine/claude-code-model-router --scope project`, or `--scope local` for you alone |
| Update it | `claude plugin update model-router@claude-code-model-router` |
| Turn it off, or on again | `claude plugin disable model-router@claude-code-model-router`, or `enable` |
| Remove it | `claude plugin uninstall model-router@claude-code-model-router`. `--keep-data` keeps its data folder, and `--scope project` or `local` removes such an install |

After one of these, run `/reload-plugins` in a session that is already open. To get updates on their own, turn on auto-update for the marketplace in the **Marketplaces** tab of `/plugin`.

## Your first session

You can work as you did before. With no setting changed, this is what you will see:

1. **A question at the start**, when your session's model or effort is below what suits planning and handing out work. Pick a setup, or stay on yours. ([The session check](#the-session-check))
2. **A pane and a line under each agent call.** Both say which model the agent runs on and why. ([In a session](#in-a-session))
3. **Work going to agents.** Once Claude has read, searched or edited a lot in one turn by itself, its next tool call is refused until it starts an agent. ([Delegation](#delegation))
4. **A check at the end of a turn.** When an agent changed files and nothing has tested them since, Claude is asked once to run a check. This is the Stop check. ([The check before a turn ends](#the-check-before-a-turn-ends))

Claude names a model and an effort for each agent from this table:

| Work | Model | Effort |
| :- | :- | :- |
| Finding, reading and listing | Haiku | `medium` |
| Writing and fixing, to a brief that settles the approach | Sonnet | `medium` |
| A judgment call with an open approach or no check to run: a design, a review, a rewrite | Opus | `high` |

A model Claude names runs no stronger than your session's own. To allow more, write a sentence that starts with "use", such as "Use opus for the review."

Two commands show what is going on. Neither costs a model turn, and only you see the answer:

- `/model-router` says whether routing is on, your limits, and how many agent calls it changed.
- `/model-router explain --model opus` says what a call that names Opus would run on, and why.

## Configuration

Find your task here. Options are set in `/config`, or in VS Code with the **Configure options** gear on the plugin's row in `/plugins`.

| You want to | Do this |
| :- | :- |
| Keep agents off costly models | Set `max_tier`, for example to `sonnet` |
| Keep agents off Haiku | Set `min_tier` to `sonnet` |
| Use a stronger model than your session's | Write "Use opus for this." in your prompt, or set `max_tier` to `opus` |
| Stop the refusals, and keep the advice to use agents | Set `delegation` to `on` |
| Let Claude do the work itself | Set `delegation` to `off` |
| Skip the check at the end of a turn | Set `verify_gate` to `false` |
| Stop the question when a session starts | Run `/model-router check off` |
| Fix one agent's model | Add it to your [override file](#rules-files): `{"agents": {"my-agent": {"model": "opus"}}}` |
| Leave one agent alone | `{"agents": {"my-agent": {"route": false}}}` in your override file |
| Keep everyday work on Haiku, for the lowest cost | `{"levels": {"standard": {"needs": 1, "effort": "high"}}}` in your override file |
| Turn routing off for this session | Run `/model-router off`. `/model-router on` turns it back on |
| Turn routing off everywhere | Set `routing_mode` to `off` |
| Choose which version `haiku` or `sonnet` runs | See [Third-party providers](#third-party-providers) |

### Options

| Option | Values, the default first | What it does |
| :- | :- | :- |
| `routing_mode` | `auto`, `off` | `off` leaves every call as it is. Your limits, the notes, the refusals and the checks stop too |
| `max_tier` | `none`, `haiku`, `sonnet`, `opus`, `fable` | The strongest model an agent may run on. A stronger one is lowered to it |
| `min_tier` | `none`, `sonnet`, `opus`, `fable` | The weakest model an agent may run on. A weaker one is raised to it at the same effort. If `max_tier` is weaker, `max_tier` wins |
| `verify_gate` | `true`, `false` | [The check before a turn ends](#the-check-before-a-turn-ends), and the notes about unchecked work |
| `session_check` | `ask`, `off` | [The question](#the-session-check) when a session starts |
| `delegation` | `strict`, `on`, `off` | How hard Claude is pushed to [hand work to agents](#delegation) |
| `session_family` | `none`, `haiku`, `sonnet`, `opus`, `fable` | The family of your session's model, when its name is a gateway's or a cloud ID that Model Router can't place |

A project's settings can't set these options.

### Rules files

Your override file is `~/.claude/model-router.json`, or `model-router.json` in `$CLAUDE_CONFIG_DIR` when you set that. It applies everywhere, and a change is read on its own.

```json
{
  "agents": {
    "code-reviewer": {"model": "opus"},
    "model-router:scout": {"level": "standard"},
    "my-agent": {"route": false}
  },
  "levels": {"complex": {"effort": "xhigh"}},
  "unnamed": {"needs": 2, "effort": "high"}
}
```

| Key | What it does |
| :- | :- |
| `agents.<name>.model` | The model for that agent, when the call names none. Use the name a call uses, such as `model-router:scout` |
| `agents.<name>.level` | The lowest [level](#the-ladder) the agent runs at. A call below it is raised |
| `agents.<name>.route` | `false` leaves the agent alone |
| `levels.<level>.needs` | How strong a model the level needs: 1 is Haiku, 2 Sonnet, 3 Opus, 4 Fable |
| `levels.<level>.effort` | The level's effort: `low`, `medium`, `high`, `xhigh` or `max` |
| `models.<name>` | Adds or re-ranks a model, with a `strength` and a `cost`. The name must be one the Agent tool accepts |
| `unnamed` | `needs` and `effort` for everyday calls that name neither a model nor an effort, in a session on a stronger model. Your own `levels.standard` turns it off |

A project can have a `.claude/model-router.json` too, with the same keys except `unnamed`. The nearest one from your start folder up to the repository's root counts. One over 64 KiB is not read.

A project's file can only raise, so a cloned repository can't put its agents on weaker models:

- It raises an agent no higher than your session's model, or than `max_tier` when you set one.
- Its rule is ignored for an agent that your own file has a `model` or `level` for.
- Its `route: false` is ignored.
- A model it adds is never used while you have a limit set.

`/model-router models` lists what a file had wrong, and what a project asked for and didn't get. To accept a project's rule in full, copy it into your own file.

## Fix a surprise

Start with `/model-router explain`, and give it what the call named: `--agent NAME`, `--model MODEL`, `--effort EFFORT`. The pane shows an agent's full reason when you click the agent.

| What you see | Why, and what to do |
| :- | :- |
| "Model Router refused a tool call: this conversation did a lot of work with no agent" | [Delegation](#delegation) is `strict`. Press Esc to end the turn, then set `delegation` to `on` or `off` |
| You asked for Opus and got Sonnet | The sentence has to start with "use" and the model's name: "Use opus for this." [Other wordings don't count](#asking-for-a-stronger-model) |
| An agent whose file says `opus` runs on Sonnet | From an Opus session, a first run goes [one model under the session's](#a-first-run-goes-under-the-sessions-model). Put the agent's file in `~/.claude/agents`, or add a rule for it |
| An agent runs on a stronger model than you want | Claude named it, or it is a [redo](#redo). Set `max_tier` |
| Every agent runs on one model | `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is set. Unset it |
| "… can't start" | The message names the setting that would run the agent outside your limits, or the list that leaves no model open. Change that one, or `max_tier` or `min_tier` |
| "this folder's … can't be read" | A project's settings file is broken in a way that could hide a model setting. Fix the file |
| "Model Router stopped this agent before its next request" | Claude Code moved the agent to a model outside your limits, and none inside could take over. Start it again with a model inside them |
| "Opus is resting after failed calls" | Two calls failed on it, or two runs went to another model. It is tried again after a day, or at once with `/model-router models reset` |
| Claude keeps going to run a test when it seemed done | An agent changed files that nothing had checked. Set `verify_gate` to `false` to stop it |
| An agent's shell changed files and no check was asked for | The folder is no Git working copy. Only edits made with file tools are seen there |
| `haiku` runs an older Haiku | Your cloud provider's alias does that. [Set the version](#third-party-providers) |
| The pane doesn't show | The terminal is narrower than 144 columns, or you closed it. Run `/model-router view` |
| `/model-router` isn't a command | The mod isn't loaded. See [Where mods are blocked](#where-mods-are-blocked) |
| "Model Router is off in this session" | Mods are blocked and Node.js is missing or too old. [Install Node.js 18 or later](#without-nodejs) |
| Nothing works in one repository | Its settings [turn the plugin off](#a-repository-can-turn-it-off) |
| A script can't parse `--json` | `claude -p` puts `model-router: ` before the answer. [Cut it](#in-a-script) |

### A repository can turn it off

A project's `.claude/settings.json` or `.claude/settings.local.json` can set `disableAllHooks` to `true`, or this plugin's `enabledPlugins` entry to `false`. Nothing in the plugin can see that, so look for those keys in a repository you don't know.

To turn it back on for one session, start Claude Code with the line that matches:

```bash
claude --settings '{"disableAllHooks": false}'
claude --settings '{"enabledPlugins": {"model-router@claude-code-model-router": true}}'
```

## In a session

You see these in a terminal, the desktop app, VS Code and on a phone. They are drawn for you alone: Claude doesn't read them and they cost no tokens. `claude -p` and the Agent SDK show none of them, and routing works there all the same.

### The status line

One line under the prompt:

```text
▁▃▅▇ routing on · 2 working · 1 failed · 4 done · $0.633 est.
```

From 75% of the [hand-off limit](#delegation) on, it also says how near Claude is to it.

### The line under an Agent call

```text
⏺ Agent(check the exports)
  ▃ Sonnet 5.6 · from Opus: everyday work · medium effort · 7s · $0.040 est.
```

It gives the model, why, the effort, and once the agent has run, its time and cost. "from Opus" means the call would have run on Opus without the router.

| Why | What happened |
| :- | :- |
| finding and reading, everyday work, work that needs judgment, the hardest work, when the others fall short | The router picked the model of that [level](#the-ladder) |
| Claude picked it, a rule picks it, the agent's own model | The model was named, and the router kept it |
| your limit is Opus, your minimum is Sonnet | `max_tier` or `min_tier` moved the call |
| no stronger than this session | The call was held to [your session's model](#a-first-run-goes-under-the-sessions-model) |
| a second try, one step up | It is a [redo](#redo) |
| Opus is resting after failed calls | The router went around a model whose calls failed |

Each family has one mark and one color: `▁` Haiku, `▃` Sonnet, `▅` Opus, `▇` Fable, and `◆` for any other. A terminal without UTF-8 gets `.`, `o`, `O`, `@` and `?`.

When Claude Code folds several background agents into one row, the line is missing. The pane still lists them.

### The routing pane

The pane opens when a session starts with you at the prompt. Claude Code shows it on its own only in a terminal of 144 columns or more, or 110 once you have opened it yourself. `/model-router view` opens or closes it. Once you close it, new sessions start without it until you open it again.

| Part | Shows |
| :- | :- |
| The top | Whether routing is on, your session's model and effort, and your limits |
| The ladder | A line for each model, the strongest on top, with a mark for each agent on the one it runs on. An agent the router moved hangs from the model it would have had. At the right, the number of agents and their cost |
| What needs you | Routing being off, or a model that rests after failed calls |
| The agents | Those at work first, then the newest: state, task, time, cost, model, reason and effort. A click, or Enter, shows the full reason. VS Code and the phone have one **Show details** button for all |
| The hand-off limit | Under `strict`, how near Claude is to a [refusal](#delegation) |
| Buttons | Turn routing on or off, try a resting model again, and close the pane |

The marks are `●` working, `✓` done, `✗` failed, `■` stopped and `○` waiting.

Costs are Claude Code's own estimates and not your bill. "At least" means one agent's cost isn't known. "No price" means Claude Code has none for that model. The pane lists the last 30 agents.

### Switch routing for this session

`/model-router off` leaves every call as it is from the next one on, and drops your limits too. `/model-router on` turns it back on, even over a saved `off`. The switch belongs to the conversation: a resume keeps it, and `/clear` drops it. To make it last, set `routing_mode` in `/config`.

### The session check

Planning and handing out work suits Opus or Fable at `medium` effort or higher, or Sonnet at `high` or higher. When a new session starts below that, Model Router asks once which model to run on, and then which effort.

- Your pick runs Claude Code's `/model` and `/effort`. Both become your default for new sessions, except `max`, which lasts for this one.
- **Stay on …** changes nothing. It then offers to ask again next session, or never. `/model-router check on` brings the question back.
- The question leaves out a model your organization blocks. `max_tier` leaves none out, since it limits only agents.

It doesn't ask in a resumed session, in one that runs as an agent, or once you have sent a prompt. Nothing else in Model Router changes your session's model.

## Commands

`/model-router` takes these. The answer is for you alone, and costs no model turn.

| Command | What it does |
| :- | :- |
| `/model-router` | Routing on or off, your limits, the session's model and effort, and this session's calls |
| `/model-router on`, `off` | [Switches routing](#switch-routing-for-this-session) for this session |
| `/model-router view` | Opens or closes [the pane](#the-routing-pane) |
| `/model-router usage [days]` | Calls, changes, models, tokens and estimated cost for each agent, over 7 days or the number you give. It goes back 180 days |
| `/model-router models` | Each model: in use, outside your limits, blocked, or resting. Also what an override file has wrong |
| `/model-router models reset` | Clears model health, so a resting model is tried again |
| `/model-router explain` | What one call would run on, and why. Add `--agent NAME`, `--model MODEL` or `--effort EFFORT` |
| `/model-router policy` | The model and effort of each level, and what each of the plugin's agents gets |
| `/model-router check on`, `off` | Sets `session_check`. It needs an interactive session |
| `/model-router:route [task]` | A skill, so it takes a model turn: Claude says which model and effort fit the task, or hands it out. Only you can start it |

The effort in the first answer is an estimate until the session's first request. `explain` knows an agent's own model and tools only after that request.

### In a script

`usage`, `models` and `explain` take `--json`. In `claude -p`, Claude Code puts `model-router: ` before the answer, so cut it before you parse:

```bash
claude -p "/model-router models --json" | sed '1s/^model-router: //'
```

Each answer has a `schema` key: `model-router.usage/2`, `model-router.models/4` or `model-router.explain/1`.

## Delegation

What Claude reads and writes itself fills its context, and goes out again with each request. So Model Router pushes long work to agents.

It counts the characters that the main conversation's own tool calls send and get back in one turn: reads, searches, edits, shell commands and web fetches. One call counts for 4,000 at most. The limit is 100,000 characters, or 200,000 once Claude has edited a file or run code. The pane calls it the hand-off limit. There:

| `delegation` | What happens |
| :- | :- |
| `strict` | Claude gets the delegation note, which says to hand the work over. Further tool calls are refused until it starts an agent |
| `on` | Claude gets the note, once per session. Nothing is refused |
| `off` | Nothing. Claude has the [table of models](#your-first-session) from your first prompt on |

Under `strict` and `on`, the table comes with the note, or with the first agent's result if that is earlier. So the first agent of a session may start with no model named, and gets the router's pick.

The count starts again when an agent starts and at each new turn. A fork, and the built-in agent that fetches web pages, don't count as an agent.

Refusals also end when an Agent call fails, or after 5 rounds of them. There are none:

- where the session can't start an agent, or runs as one itself
- with routing off, or under `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`
- [where mods are blocked](#where-mods-are-blocked)

A refusal stands even if you told Claude to do the work itself. Set `delegation` to `off` for that.

## Who decides the model

![Who decides the model, strongest first.](assets/precedence.svg)

To choose a model yourself, set it in one of these places. A place higher in the table wins:

| Where | Good for |
| :- | :- |
| `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` | Every agent on one model, with no routing. The router sets only the effort |
| A model on the call | One piece of work. Ask Claude for it in your prompt |
| `agents.<name>.model` in your [override file](#rules-files) | One agent, everywhere |
| `model` in the agent's own file | An agent you wrote. `inherit` means the model of the conversation that starts it |
| `CLAUDE_CODE_SUBAGENT_MODEL` | All agents that name no model |

With none of these, an agent that can't edit, write or run commands gets Haiku, and so do the built-in Explore and Plan. Any other gets Sonnet. The router never reads the brief to decide.

Your limits and [your organization's lists](#organization-allowlists) hold whatever was picked. If that model is closed or resting, the strongest usable one under it runs, or the next one up where there is none.

No call can move `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, or `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` for workflow stages. An agent they would run outside your limits is refused, unless your organization's managed settings set them.

A model name the router can't place gets the router's pick under a limit, and is left alone without one.

The effort is filled in only when nobody chose one. The call, the agent's file, `CLAUDE_CODE_EFFORT_LEVEL` and `CLAUDE_CODE_SUBAGENT_EFFORT` all count as a choice. [ARCHITECTURE.md](ARCHITECTURE.md#how-a-call-is-decided) has the whole order.

### A first run goes under the session's model

With no `max_tier`, two bounds keep work off costly models:

- **The session bound**: a model named on a call runs no stronger than your session's.
- **The first-run line**: from Opus or Fable, a call that names no model starts under your session's model.

| Your session | Call names a stronger model | Call names a weaker one | Call names none |
| :- | :- | :- | :- |
| Haiku | Haiku | | Haiku |
| Sonnet | Sonnet | as named | up to Sonnet |
| Opus | Opus | as named | up to Sonnet |
| Fable | | as named | up to Opus |

Your own choices lift both, each to the model it names: a rule or `levels` in your override file, an agent file in your own folder, `CLAUDE_CODE_SUBAGENT_MODEL` in your shell or settings, `min_tier`, and asking in your prompt.

A project's rule, agent file or variable lifts neither. Another plugin's agent file lifts only the session bound. This plugin's `architect` and `reviewer` start on Opus in any session, within your limits.

### Asking for a stronger model

Write a sentence that starts with "use" and the model's name. After the name may come a version, the word "model" or "agents", and then a comma, the sentence's end, or a word such as "for", "to", "on" or "here".

- It counts: "Use opus for the review.", "Please use the opus model."
- It doesn't: "using opus", "use opus?", "no, use opus", and anything in quotes, code or pasted text.

If your prompt has pasted text, put the sentence before or after all of it. The strongest model you asked for holds for the rest of the conversation, even if you take it back. `max_tier` still caps it.

## The ladder

| Level | For | Model | Effort |
| :- | :- | :- | :- |
| `lookup` | finding and reading | Haiku | `medium` |
| `standard` | everyday work | Sonnet | `medium` |
| `complex` | work that needs judgment | Opus | `high` |
| `hardest` | the hardest work | Opus | `high` |
| `frontier` | when the others fall short | Fable | `high` |

A model named on a call gets the effort of its lowest level. A model weaker than its level needs runs one effort step higher, up to `xhigh`: Opus named in a Sonnet session runs on Sonnet at `xhigh`. On your session's own model, an agent gets at least the session's effort. `maxEffortLevel` in your settings caps the effort.

A new version of a model needs no update here. Calls name `haiku`, `sonnet`, `opus` or `fable`, and Claude Code picks the version.

## Redo

When a check fails or a report has a gap, Claude sends the call again with "Redo:" in front of its description. The new run goes one step above the last one:

1. While the last run was below `high` effort, one effort step up.
2. Then the next stronger model, one effort level below that run's and at least `medium`.
3. With no stronger model left, more effort, up to `max`.

So work that began on Sonnet at `medium` goes to Sonnet at `high`, then to Opus at `medium`. A redo that names more than that runs as named.

The router finds the last run by its agent and description, within 30 minutes in the same session. A redo stays inside your limits. With no `max_tier`, it goes no higher than the session bound. Workflow stages are never redone.

## The check before a turn ends

![The check before a turn ends.](assets/stop-checks.svg)

This is the Stop check. When an agent changed a project file and no check started after that, Claude is asked once, before the turn ends, to run one. For work that no command can check, such as a document, it is asked for a review by `model-router:reviewer`. The ask costs one more turn.

Edits Claude makes itself bring no ask. The ask also waits while other agents still run in the background.

These count as a check, in the main conversation or in an agent:

- a test runner, linter or type checker, such as `pytest`, `npm test`, `make check`, `ruff check` or `tsc`
- a script in the project that is named for a check, such as `run_checks.sh` or `bin/test`
- running the changed file itself
- a review by an agent with "review" in its name that read something and answered

A check that failed counts, since Claude then knows. These don't count:

- a check that never started or found no tests
- a dry run, or a command that only lists, prints or builds
- a check script outside the project
- Claude reading the work over

If your project's check isn't recognized, give it a name such as `run_checks.sh`, or run it through `make check` or `npm test`.

**Files changed by a shell command** are found through Git. In a folder that is no Git working copy, they go unnoticed and no check is asked for. Deleted files, files Git ignores, and build or install folders such as `node_modules` and `dist` don't count either.

Claude also reads a line beside an agent's report when the agent's shell changed files, with up to 8 names, and when work comes back unchecked. A `general-purpose` agent starts with a note on what counts as a real check. `verify_gate` set to `false` stops all of this.

## Role agents

The plugin brings five agents. Claude picks them when they fit, and you can name them:

| Agent | For | Model | Effort |
| :- | :- | :- | :- |
| `model-router:scout` | finding files, symbols and settings | Haiku | `medium` |
| `model-router:verifier` | running tests, linters and builds | Haiku | `medium` |
| `model-router:implementer` | writing code to a settled plan | Sonnet | `medium` |
| `model-router:architect` | a design, or a cause nobody has found | Opus | `high` |
| `model-router:reviewer` | risky changes, and work no command can check | Opus | `high` |

None of them can start agents of its own. Your limits hold for them too.

## Workflows, teams and forks

- **Workflow stages** are routed like any call. The router raises a stage's effort and never lowers it. `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` decides the model of each one, whatever its script names.
- **Teammates** keep one model for all their tasks, so one that nothing names a model for starts at the `standard` level or above.
- **Forks**, and skills with `context: fork`, run on the conversation's model, or the one the skill names. Under a limit, the mod's step guard holds each request they make to it.

## Third-party providers

On a cloud provider, an alias can run an older version than on the Anthropic API:

- `haiku` runs Haiku 4.5 on Amazon Bedrock, Claude Platform on AWS, Google Cloud and Microsoft Foundry.
- On Bedrock in the EU and Asia Pacific, `sonnet` runs Sonnet 4.5 and `opus` runs Opus 5.5 until your account lists the 5.6 version under a regional prefix.

[Claude Code's table](https://code.claude.com/docs/en/model-config.md#model-aliases) has the current state. To choose the version yourself, set the alias's variable in `~/.claude/settings.json`, to a model ID your account can use or, on Foundry, to your deployment's name:

```json
{
  "env": {
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "your-haiku-model-id",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "your-sonnet-model-id"
  }
}
```

Model Router follows it, and your limits go by the model it names. The setting applies to all of Claude Code. On Bedrock, Google Cloud's Agent Platform and Foundry, the Haiku one also moves background tasks, such as session titles, to Haiku.

If your session's own model has a name such as an inference profile's ARN, set `session_family` so agents are held to the right model.

## Organization allowlists

The router reads `availableModels`, `deniedModels`, `modelOverrides` and `maxEffortLevel`, and never picks a model they close. Where they leave nothing open that fits, the call is refused. The message names the models that are open and what to change.

An organization can also stop the plugin's code from running. `allowManagedModsOnly` blocks its mod, which the next section is about. `allowManagedHooksOnly` and a managed `disableAllHooks` stop its settings hooks as well, so nothing routes and no limit holds.

## Where mods are blocked

Model Router runs as a mod, which is plugin code inside Claude Code. An organization can allow only its own mods, with `allowManagedModsOnly`. The plugin then works from settings hooks, which need Node.js 18 or later on your `PATH`. An administrator can also [install Model Router as the organization's own mod](https://code.claude.com/docs/en/plugins/mods/admin.md#install-your-organizations-mods).

| | Mod | Settings hooks with Node.js | Shell guard, without Node.js |
| :- | :- | :- | :- |
| Picks model and effort for each Agent call | yes | yes | no |
| Your limits, as an agent starts | yes | yes | yes, by refusing |
| Your limits, on agents already running | yes | no | no |
| Redos and the Stop check | yes | yes | no |
| Workflow stages | yes | no | no |
| The delegation note and refusals | yes | no | no |
| `/model-router`, status line, pane, session check | yes | no | no |

### With Node.js

At a session's first prompt, at most once a week, you see "Model Router runs from settings hooks here, since its mod isn't loaded". Options in `/config` and your override file work as usual. `/model-router:route` still says what the router would do.

Nothing here can hold an agent once it runs, so under a limit more is refused at the start: a fork, unless your session's model is known to be inside, and a skill with `context: fork`, unless its model is. The message says what to change. If an agent moves outside your limits while it runs, Claude is told with its report.

### Without Node.js

The same goes for a Node.js older than 18. At a session's first prompt you see "Model Router is off in this session", with the reason. Nothing is routed. If you set `max_tier` or `min_tier`, the shell guard still holds them:

- An agent starts only when its call names `haiku`, `sonnet`, `opus` or `fable` inside your limits. Claude is told which names work.
- Forks, and skills with `context: fork`, are refused. So is a skill Claude calls when no file shows what it does.
- An agent is also refused where a setting could move that name to another model, such as `modelOverrides` or an `ANTHROPIC_DEFAULT_*_MODEL` variable.

Install Node.js 18 or later to get routing back. `node --version` shows whether your shell finds it.

With Node.js in place, the shell guard also answers for a single hook that fails or takes longer than 6 seconds.

## What it stores

| Where | What | Kept |
| :- | :- | :- |
| The session's transcript | The routing switch, what Claude was told, the runs a redo could climb from with each call's short description, and which files changed | with the transcript |
| The plugin's own store, under `~/.claude/plugins/` | Model health, each day's calls, tokens and cost estimates, and whether you closed the pane | 180 days for the daily counts |
| The plugin's data folder, only where mods are blocked | The same record, one file for each session, and model health | 14 days for a session's file |

It stores no prompt and no brief, and opens no network connection of its own. [SECURITY.md](SECURITY.md) has the details.

## What it can't do

- It doesn't hold these to your limits: a WebSearch request (`CLAUDE_CODE_WEB_SEARCH_MODEL`), the advisor (`advisorModel`), a teammate in a terminal pane of its own, and a session started with `claude --agent`. When a project sets one of the first two above `max_tier`, you get a notice as the session starts.
- It doesn't try a failed call again. Set `fallbackModel` in Claude Code for that.
- It never changes which agent runs and never approves a tool call. If another plugin's hook rewrites the same Agent call, Claude Code doesn't say which one wins.
- It doesn't run under `claude --bare`, which starts no plugin hooks or mods.
- It doesn't watch usage credits. On a plan where Fable bills to them, an agent on Fable can stop at Claude Code's consent prompt, and `claude -p` bills without asking. `max_tier` at `opus` keeps agents off Fable.
