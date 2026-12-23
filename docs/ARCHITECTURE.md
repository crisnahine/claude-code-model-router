<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="FAQ.md">Questions</a> &nbsp;&middot;&nbsp; Next: <a href="GLOSSARY.md">Glossary</a></p>
<!-- End of page head. -->

# Architecture

Model Router decides which model and effort each agent of a Claude Code session runs on, inside the limits the user sets. This page is for a contributor who opens the code for the first time. The [guide](GUIDE.md) explains the options, the [glossary](GLOSSARY.md) the words, and [CONTRIBUTING.md](../CONTRIBUTING.md) the commands. All paths below start at `plugins/model-router/` unless they say otherwise.

## Two paths, one router

![Two paths, one router. Where Claude Code loads mods, hooks/router.ts hears its events. Where it doesn't, the settings hooks run scripts/router.mjs with Node.js. Both use the same decision code, hooks/core. Where Node.js is missing or fails, guard.sh holds the limits alone.](assets/two-paths.svg)

Claude Code can run a plugin's code as a mod, inside its own process, or as settings hooks, one command for each event. An organization can block mods, so the plugin ships both. `hooks/hooks.json` registers them side by side.

| Path | Runs where | What it does |
| :- | :- | :- |
| The mod: `hooks/router.ts` | Claude Code loads the plugin's mod | Everything: routes each start, holds each request of a running agent, draws the pane and answers `/model-router` |
| The Node.js entry: `scripts/router.mjs` | The mod isn't loaded, and Node.js 18 or later is on `PATH` | Routes each Agent call, tells Claude the same notes and asks for the same checks. It can't reach an agent that runs |
| The shell guard: `scripts/guard.sh` | The mod isn't loaded, and Node.js is missing or its check failed | Routes nothing. Under `max_tier` or `min_tier` it refuses what it can't tell is inside them |

Every settings hook runs `scripts/hook.sh EVENT`, which picks the path. As a session starts, the mod writes the process ID of its Claude Code into the variable `MODEL_ROUTER_MOD`. Where that equals `CLAUDE_PID`, `hook.sh` exits at once, so nothing is done twice. A Claude Code started from inside the session inherits the variable but has another process ID, so its own hooks still work. Where an organization blocks plugin hooks as well, nothing of the plugin runs.

## The parts

```text
hooks/router.ts     the mod's entry: hears each event and hands it to a part
hooks/mod/          the mod's parts: what is read, set, asked and kept through Claude Code
hooks/view/         the mod's drawings
hooks/core/         the decision and every text Claude reads, shared by both paths
hooks/hooks.json    names the mod and registers the settings hooks
classic/            source of the Node.js entry
scripts/            hook.sh, guard.sh and router.mjs, which is built from classic/
config/models.json  the models, their strength, the levels and the recommended setups
agents/             the five role agents
skills/route/       /model-router:route, the routing rules for Claude to read
types/index.d.ts    the types of what the mod keeps in $.state
evals/              the paid eval cases
```

### `hooks/core`: what is decided and said

Core starts nothing, reads no file and calls no Claude Code function. Each path gathers the facts, hands them over and acts on the answer. The two paths can't disagree on a decision, and a test needs no Claude Code.

| Files | Own |
| :- | :- |
| `world.ts`, `config.ts`, `lists.ts` | What was read from the machine, turned into what the router decides by: the options, the override files, and Claude Code's model lists and effort settings |
| `registry.ts`, `levels.ts`, `ids.ts` | The models and how they rank, the levels and efforts, and how a model ID is read |
| `setup.ts`, `claude.ts` | Which models are usable here, which model each name really runs, and what Claude Code does with a call by itself |
| `call.ts` | One Agent call: its facts, the decision, and what is sent for it. Both paths enter here, through `routeCall` |
| `route.ts`, `pick.ts`, `project.ts`, `limits.ts` | The decision: the order of its steps (`decide`), the model and effort (`pickFor`), how far a project's files count, and the refusals |
| `steps.ts` | One request of a running agent, held to the limits |
| `book.ts`, `records.ts`, `work.ts`, `usage.ts` | What is kept: the conversation's record, model health and the runs a redo climbs from, unchecked work, and usage by day |
| `notes.ts`, `after.ts`, `request.ts`, `session.ts`, `report.ts` | The texts: the table and the notes, the offer after a failed model, a model the prompt names, the session check, and the command's answers |
| `agents.ts`, `checks.ts`, `text.ts`, `types.ts` | Readers and types: an agent file's front matter, whether a shell command is a check, loosely typed values |

### `hooks/mod`: the adapter to Claude Code

| Files | Own |
| :- | :- |
| `live.ts`, `machine.ts`, `agents.ts`, `storage.ts` | What one load of the mod knows, the settings and files it reads through Claude Code, the file behind an agent, and the plugin's store |
| `spawns.ts`, `requests.ts`, `compaction.ts`, `ends.ts` | An agent's life: its start, each request, its compaction and its end |
| `turns.ts`, `tools.ts`, `results.ts` | The main conversation's prompts and turns, its tool calls, and what comes back from an Agent or Workflow call |
| `delegation.ts`, `changes.ts` | The count that brings the delegation note, and the files agents changed with the checks that ran |
| `check.ts`, `command.ts`, `actions.ts` | The session check, `/model-router`, and what the pane's buttons do |
| `board.ts`, `status.ts` | What the drawings are drawn from |

`hooks/view` reads what `board.ts` and `status.ts` left in `$.state`, and decides nothing. `draw.ts` is its entry. `terminal.ts` draws the pane for a terminal and `app.ts` for the desktop app, VS Code and the phone.

### `classic`: the adapter to files

`main.ts` runs one process for each event, and `events.ts` maps the event to its handler. `calls.ts` handles Agent calls, `runs.ts` an agent's start and stop, `turns.ts` prompts and the end of a turn, and `skills.ts` skills that start an agent. `machine.ts` reads the settings files, `agents.ts` finds agent files, `log.ts` reads transcripts and `store.ts` keeps the state.

`tools/bundle.sh`, at the repository's root, builds `classic` and the parts of core it uses into `scripts/router.mjs`. Run `sh tools/bundle.sh` after a change to either and commit the result. CI fails when the committed file is stale.

## One Agent call through the mod

1. **Claude calls the Agent tool** (`tool.call`). The mod keeps the `effort` the call names, because the start event doesn't carry it.
2. **The agent is about to start** (`agent.spawn`, `spawns.ts`). `look` reads the settings, the options and model health. `routeCall` decides. The mod then sets the model, adds the start note to the brief, or refuses the call with a reason for Claude.
3. **Its turn starts** (`turn.start`). The first request can go out before the start has returned the agent's ID. The effort is then found by the prompt the agent starts with.
4. **Each request goes out** (`turn.step`, `requests.ts`). The step guard holds its model to the limits, and the effort is set here, since a start can't set one.
5. **Its conversation is compacted** (`session.compact`, `compaction.ts`). No `turn.step` hears the request that makes the summary. Claude Code sends it on the model of the agent's last answer, which was held. After a request that was too long it takes the agent's own model, so the mod makes that summary itself, on the held one. Before an agent's first request the mod leaves the conversation as it is, and that request goes out held.
6. **Its turn ends** (`turn.complete`, `ends.ts`). The mod records the usage, and the model and effort of the last request, which a redo climbs from.
7. **The call returns** (`results.ts`). A model error counts against the model's health and brings Claude the offer of another one. The main conversation gets the lines that wait for it, such as the one on unchecked work.

A fork runs on its conversation's model and a resumed run on its first run's, whatever a hook sends. Both pass step 2 as they are, and step 4 holds them. A workflow stage has no Agent call, so its path begins at step 2.

## One Agent call without the mod

1. **`PreToolUse`** runs `hook.sh agent`, which starts `router.mjs` with an empty `NODE_OPTIONS`. A repository's settings could otherwise load code of their own into it.
2. `beforeAgent` in `calls.ts` reads the settings files, the session's file and model health, and calls the same `routeCall`. The answer is the call rewritten with a model alias and an effort, or a refusal.
3. **`SubagentStart`** gives the agent its start note.
4. **`SubagentStop`** reads the agent's transcript for the models it ran on, what it changed and which checks it ran.
5. **`PostToolUse`** or **`PostToolUseFailure`** closes the run, judges model health and gives Claude the same lines as the mod.

Nothing here can hold an agent once it runs, so under a limit the check comes before the start. A fork is refused unless its conversation's model is known to be inside. So is a skill with `context: fork`, which starts an agent with no Agent call (`skills.ts`), unless the model it runs on is known to be inside. Where an agent moved outside the limits during its run, Claude is told with its report. A workflow stage has no Agent call either, and nothing routes it on this path.

`main.ts` gives up after 6 seconds, under the 10 that Claude Code allows the hook. Claude Code lets a call through when its hook times out. An early exit gives `hook.sh` time to run the shell guard.

### With the shell guard

`guard.sh` reads the settings with `sed`, `grep` and `tr`. With no limit set it lets every call through. Under a limit, an agent starts only when its call names a model inside the limits and no setting could run that name elsewhere. A fork is refused, and so is a skill that starts an agent. A skill Claude calls is refused too when no file shows what it does. The first prompt of a session tells the person that routing is off and how to get it back.

## How a call is decided

A level says how much reasoning the work needs, and runs on the weakest usable model that is strong enough for it. The levels are in `config/models.json`:

![The ladder: lookup on Haiku at medium, standard on Sonnet at medium, complex and hardest on Opus at high, frontier on Fable at high.](assets/ladder.svg)

`pickFor` finds who names the model. The first of these that applies wins:

1. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, which leaves the router only the effort. For a workflow stage, `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` does the same.
2. The call itself.
3. The user's rule for this agent, then a project's rule where it isn't weaker.
4. The agent's own file. `inherit` means the model of the conversation that calls it.
5. `CLAUDE_CODE_SUBAGENT_MODEL`.
6. The agent's tools: lookup for an agent that only reads, standard for any other and for every teammate.

The model is then held, in this order:

- Standard work runs no stronger than the session's model, unless the user moved the standard level.
- With no `max_tier`, the session bound applies: the session's model, or a stronger one the user asked for. The user's own rule, agent file or variable can raise it. A project's can't.
- A call that names no model stays under the first-run line, the strongest usable model below the session's. The user's own choices can raise it, and the `reviewer` and `architect` agents are exempt. There is no line where it would be the weakest model of all, as in a session on Sonnet or Haiku.
- `clamp` moves the pick to the strongest usable model at or under it, else to the next one up. Usable means inside `max_tier` and `min_tier`, open in the model lists, and not routed around.

Effort is the level's own when nobody chose one, and one step more, up to `xhigh`, on a model weaker than the level needs. On the session's own model, a call from the main conversation gets at least the session's effort. `maxEffortLevel` and `lockedEffortLevel` hold the result.

A project's files can raise a call and never lower it. While the session's model is unknown and no `max_tier` is set, nothing would bound that raise, so `project.ts` compares the call with and without the project's values. [SECURITY.md](SECURITY.md) has the full rules on whom the router trusts.

### Redos

![Redo escalation: a call runs on Haiku at medium. Its redo runs on Haiku at high, and a redo of a run at high moves to Sonnet at medium.](assets/redo-escalation.svg)

A call whose `description` starts with "Redo:" climbs from the run it redoes, found by the agent and the rest of the description. The run must have answered in the last 30 minutes. With none on record, the call climbs from what it would have run at unmarked.

Below `high`, a redo gets one more step of effort on the same model. From `high` up it moves to the next stronger usable model, one effort step lower and never under `medium`. With no stronger model it gets one more effort step, up to `max`. Workflow stages are never redone.

## What Claude is told

`notes.ts` and `work.ts` hold the texts, and `book.ts` says when each is due, so Claude reads the same on both paths:

- **The table** of models by kind of work comes with the first Agent or Workflow result, and never at a prompt. A session that starts no agent isn't told anything. It comes again after a compaction or a change of the session's model.
- **The delegation note** comes once, with `delegation` at `on`, when the main conversation has moved 100,000 characters in a turn with no agent started, or 200,000 once it edited a file or ran code. Only the mod counts them.
- **Unchecked work** brings a line beside the agent's report, and the Stop check before the turn ends. The mod learns of changes from tool calls and file times, the Node.js path from the agent's transcript, Git and file times. The main conversation's own edits bring no ask.

## Where state is kept

| Where | What | How long |
| :- | :- | :- |
| `$.state`, key `book` | The conversation's record (`book.ts`): the routing switch, the model the user asked for, what Claude was told, lines that wait, the call counts, runs, efforts and unchecked work | As long as the transcript |
| `$.state`, other keys | What the drawings show | The session |
| `$.store` | Model health, usage by day, whether the pane was closed, and the last session that got the session check | Usage for 180 days, the rest until replaced |
| The mod's memory (`live.ts`, `delegation.ts`) | Settings already read, each agent's requests, and the delegation count | Until the mod reloads |
| `sessions/<id>.json` in the plugin's data folder | The Node.js path's record of the same book, with the session's model and the calls under way | 14 days |
| `health.json` in the plugin's data folder | The Node.js path's model health, and when the person was last told that the mod isn't running | Until replaced |

The book belongs to the transcript, so a rewind or a resume brings back an older one. The mod reads it again at each prompt and turn. Anything can edit a transcript, so `bookIn` takes each part only in the shape it was written in.

Sessions and hooks write at the same time. The mod writes with a version and tries again when another write came first. The Node.js path takes a lock file, waits 1.5 seconds at most, and goes on without it after that. A failed write loses only that change, and no answer depends on it.

## Decisions that may surprise you

**`$` goes only to top-level function declarations.** Claude Code reads the mod's source before it loads it. When `$` is passed to a method or an arrow function, it drops the whole mod and shows nothing in the session. The names given to `$.env.get` must be string literals for the same reason. `claude plugin validate` reports both.

**A failure lets the event go on.** Each handler in `router.ts` has a `.catch` that passes the event on as it came, so a bug costs routing and never a session. The exceptions hold the limits. A failed `turn.step` still holds a request by its model's name, and a failed compaction is skipped under a limit.

**No hook sets `onFailure: "block"`.** Claude Code offers it to stop a call when its hook fails. It can't be set for a limit alone, so a computer without `sh` would refuse every agent, also with no limit set and where the mod runs. `guard.sh` stands in for the router instead.

**A project's settings that can't be read refuse the start.** They could run a model name on another model, so a guess could pass the user's limits.

**Every call gets a model written on it.** Once a limit or the session's model is known, a call that names none gets one. Claude Code runs the call's model before any agent file's, so the limit holds even where the router misread the file.

**The router sends aliases.** `haiku`, `sonnet`, `opus` and `fable` go out, and Claude Code picks the version. A new model version then needs no release of this plugin. An exact ID goes out only where someone named it, where the agent inherits a `[1m]` model, or where the model lists permit only versions.

**The brief never chooses the model.** Reading it for hard or easy work would be a guess that nobody can check. The level comes from what the agent's tools can do.

**The redo mark is in `description`.** Claude rewrites the brief when it sends work again, and leaves that field as it was.

**The step guard exists beside the spawn.** A fork, a skill and a `fallbackModel` chain all put an agent on a model with no start to route. Claude Code also forgets a changed model after each request, so the guard holds every one. The requests of WebSearch and of `advisorModel` don't reach it, so a line at the session's start names those that would pass `max_tier`.

**With no limit set, the step guard is nearly idle.** It then looks only at an agent moved off its first model, and holds it only where a project's `fallbackModel` chain made it stronger than the session's.

**Model health gives way.** A model that failed twice is routed around for a day. Where that would leave no usable model, the filter is dropped. A failure of an exact version someone named doesn't count, since it says nothing of the alias.

**The router doesn't push for agents.** Versions up to 0.2.8 did. On the same 18 tasks they cost 1.68 times as much as plain Claude Code and took 2.36 times as long, and solved 58 of 59 runs against 54 of 56. Claude Code's own advice to a session is to start none when in doubt. So the default adds nothing until an agent starts, and `delegation: on` is one note that refuses nothing.

**`classic` is outside `hooks`.** `claude plugin validate` types every file under `hooks` as mod code, and the Node.js entry isn't that.

## Compatibility

A change that breaks one of these shapes gives it a new version, and the old one stays readable:

| Shape | Version | What breaks it |
| :- | :- | :- |
| `config/models.json` and `model-router.json` | `schema: 1`, which a file without one also is | Removing or renaming a key, changing its type or meaning, or taking fewer values |
| `/model-router explain --json` | `model-router.explain/1` | Removing, renaming or redefining a key. A new key keeps the version |
| `/model-router models --json` | `model-router.models/4` | The same |
| `/model-router usage --json` | `model-router.usage/2` | The same |

An override file with a newer `schema` is read as far as this release understands it, and `/model-router models` names it. The book, model health and the session files have no version. Each is read part by part, and a part in another shape counts as empty.

## What the plugin never does

- It makes no network call of its own. The mod asks Claude Code for one kind of model request, the summary for a held agent whose request was too long.
- It approves no tool call. No hook answers `permissionDecision: "allow"`.
- It changes nothing of an Agent call but the model and the effort, and adds the start note after the brief.
- It writes no setting but its own `session_check`, when the person asks for that. `/model` and `/effort` run only for a setup the person picks.

## Tests

At the repository's root, `tests/mod/` holds the tests of core, the mod and `classic`. `load.ts` there lets Node.js run the source as it is. `invariants.test.ts` checks random calls on random machines against the limits. `classic.test.ts` checks that the Node.js path gives the answer core gives. `tests/test_guard.py` covers the shell guard, and the plugin's own `hooks/view.test.ts` the drawings. [TESTING.md](TESTING.md) has every gate and its command.
