<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="FAQ.md">Questions</a> &nbsp;&middot;&nbsp; Next: <a href="STRATEGY.md">Strategy</a></p>
<!-- End of page head. -->

# Architecture

Model Router decides which model and effort each agent of a Claude Code session runs on, inside the limits the user sets. With `session_routing` on, its mod also chooses the model of the main conversation. This page is for a contributor who opens the code for the first time. The [guide](GUIDE.md) explains the options, the [glossary](GLOSSARY.md) the words, [SECURITY.md](SECURITY.md) what the plugin reads, runs, stores and sends, and [CONTRIBUTING.md](../CONTRIBUTING.md) the commands. All paths below start at `plugins/model-router/` unless they say otherwise.

## Two paths, one router

![Two paths, one router. Where Claude Code loads mods, hooks/router.ts hears its events. Where it doesn't, the settings hooks run scripts/router.mjs with Node.js. Both use the same decision code, hooks/core. Where Node.js is missing or fails, guard.sh holds the limits alone.](assets/two-paths.svg)

Claude Code can run a plugin's code as a mod, inside its own process, or as settings hooks, one command for each event. An organization can block mods, so the plugin ships both. `hooks/hooks.json` registers them side by side.

| Path | Runs where | What it does |
| :- | :- | :- |
| The mod: `hooks/router.ts` | Claude Code loads the plugin's mod | Everything: routes each start, holds each request of a running agent, chooses the main conversation's model where `session_routing` is on, draws the pane and answers `/model-router` |
| The Node.js entry: `scripts/router.mjs` | The mod isn't loaded, and Node.js 18 or later is on `PATH` | Routes each Agent call, tells Claude the same notes and asks for the same checks. An agent that runs outside the limits gets one request there, and is stopped at its next tool call |
| The shell guard: `scripts/guard.sh` | The mod isn't loaded, and Node.js is missing or its check failed | Routes nothing. Under `max_tier` or `min_tier` it refuses what it can't tell is inside them, and it stops an agent that runs above `max_tier` |

Every settings hook runs `scripts/hook.sh EVENT`, which picks the path. `step` comes before each tool call, so its own command first looks whether a limit is set and the mod runs, and mostly ends there. As a session starts, the mod writes the process ID of its Claude Code into the variable `MODEL_ROUTER_MOD`, and behind it the ID of a small child process it holds open. Where the first equals `CLAUDE_PID` and the child still runs, `hook.sh` exits at once, so nothing is done twice. The hook at the session's start runs before the variable is there, so it goes on. So does one event under `max_tier`: the end of a hook of type `agent`, which no mod hears where Claude Code's [built-in guard](SECURITY.md#which-part-runs) loads. Claude Code ends the child as it unloads the mod, also in mid-session after a crash, and from the next call on the settings hooks do the work. A Claude Code started from inside the session inherits the variable but has another process ID, so its own hooks still work. Where an organization blocks plugin hooks as well, nothing of the plugin runs.

## The parts

```text
.claude-plugin/     plugin.json: the version, and the options with their defaults
hooks/router.ts     the mod's entry: hears each event and hands it to a part
hooks/mod/          the mod's parts: what is read, set, asked and kept through Claude Code
hooks/view/         the mod's drawings
hooks/view.test.ts  the test of the drawings, for `claude plugin test`
hooks/core/         the decision and nearly every text Claude reads, shared by both paths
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
| `world.ts`, `config.ts`, `lists.ts` | What was read from the machine, turned into what the router decides by: the override files, and Claude Code's model lists and effort settings. `config.ts` also names a mistyped option |
| `registry.ts`, `levels.ts`, `ids.ts` | The models and how they rank, the levels and efforts, and how a model ID is read |
| `setup.ts`, `claude.ts` | What the user set in the plugin's options (`optionsOf`). Which models are usable here, which model each name really runs, which ones it may end on under a limit, and what Claude Code does with a call by itself. `known` tells which family a name counts as, and `ranFamily` which one a run used |
| `call.ts` | One Agent call: its facts, the decision, what is sent for it, what the call ends on and whether the router changed it. Both paths enter here, through `routeCall` |
| `route.ts`, `pick.ts`, `limits.ts` | The decision: the order of its steps (`decide`), the model and effort with the bound on a project's files (`pickFor`), and the refusals |
| `steps.ts` | One request of a running agent, held to the limits |
| `spared.ts` | What the limits make of an agent that a rule's `route: false` leaves alone, for `explain`, the policy and the pane |
| `book.ts`, `records.ts`, `work.ts`, `usage.ts` | What is kept: the conversation's record, model health and the runs a redo climbs from, unchecked work, and usage by day. `book.ts` also reads from the command line how Claude Code was started |
| `guide.ts` | The [guide](GLOSSARY.md#the-plugin), by which Claude chooses an agent's model |
| `conversation.ts` | The main conversation's own model: the text a prompt is sorted by, what its answer leads to, and the record of where the conversation is |
| `notes.ts`, `after.ts`, `request.ts`, `session.ts`, `report.ts` | The other texts: the notes, the offer after a failed model, the models a prompt asks for, what the main conversation runs on, and the command's answers |
| `lean.ts` | Which skills an agent's list leaves out, which tool it isn't shown, and for which agents |
| `agents.ts`, `checks.ts`, `text.ts`, `types.ts` | Readers and types: the front matter of an agent's or a skill's file, whether a shell command is a check and passed, loosely typed values |

### `hooks/mod`: the adapter to Claude Code

`router.ts` hears these events and hands each to one of the parts below:

| Events | What they tell |
| :- | :- |
| `session.start`, `session.attach`, `session.load`, `session.end` | A session opens, an app joins it, another record takes the place of its own, and it ends |
| `prompt.submit`, `session.append`, `skill.prompt`, `classic.Stop` | A prompt, a row beside it, a skill that was loaded, and that the turn is about to end |
| `agent.offer`, `tool.describe`, `tool.offer`, `prompt.attachment`, `attribution.text` | What Claude or an agent is about to read: the types of agents, the tools, the lists beside a prompt, and the line that signs a commit |
| `tool.call`, `agent.spawn`, `classic.SubagentStart`, `turn.start`, `turn.step`, `session.compact`, `agent.report`, `turn.complete` | A tool call, and an agent from its start to its report |
| `classic.PostModelSwitch`, `settings.read`, `command.run` | A change of the model or of a setting, and `/model-router` or `/effort` typed |
| `ui.render`, `ui.close` | A drawing is due, and the person closed the pane |

| Files | Own |
| :- | :- |
| `live.ts`, `machine.ts`, `agents.ts`, `storage.ts` | What one load of the mod knows, the settings and files it reads through Claude Code, the file behind an agent, and the plugin's store |
| `spawns.ts`, `requests.ts`, `compaction.ts`, `ends.ts` | An agent's life: its start, the hold of each request to the limits, its compaction and its end. The request itself goes out in `turns.ts` |
| `guide.ts` | The guide, added under the list of agents, or under the built-in guard to the descriptions of the `Agent` and `Workflow` tools |
| `lean.ts` | The list of skills an agent starts with, shortened as Claude Code adds it, and the tool that is kept from it |
| `conversation.ts` | The main conversation's own model with `session_routing` on: the request that sorts a prompt, what the person picked, and where each request goes |
| `names.ts` | What Claude is told of the model it runs on there: the line that signs a commit, a sentence beside it, and one in the prompt of a fork |
| `turns.ts`, `tools.ts`, `results.ts` | The main conversation's prompts and turns, and each agent's requests with their effort (`agentStep`). The tool calls, and what comes back from an Agent or Workflow call |
| `searches.ts`, `progress.ts`, `settings.ts` | What no `turn.step` hears, held to `max_tier`: an agent's web searches, the summaries of what it is at, and the hooks and the advisor that Claude Code's settings name a model for |
| `changes.ts` | The files agents changed, with the checks that ran |
| `effort.ts`, `command.ts`, `actions.ts` | What tells the main conversation's effort between its requests, `/model-router`, and what the pane's buttons do |
| `board.ts`, `status.ts` | What the drawings are drawn from, and how the pane opens and closes |
| `offer.ts` | When the line above the prompt offers the pane, and the sentence for a screen reader in its place |
| `looks.ts` | The look of the pane: the option's, or the one chosen since in the pane or by the command, and saving that |

`hooks/view` draws what `board.ts` and `status.ts` left in `$.state`, and its drawings decide nothing. `draw.ts` is its entry. `terminal.ts` draws the pane for a terminal and `app.ts` for the desktop app, VS Code and the phone, which the mod types name as a surface. `answers.ts` draws what `/model-router` answers in a terminal. `list.ts` says which agents the pane lists, in what order and in which groups, and draws nothing. `facts.ts`, `ladder.ts`, `marks.ts`, `parts.ts` and `svg.ts` hold what the drawings share.

`why.ts` is the exception, since `spawns.ts` and `status.ts` call it and no drawing does. It has the few words for each reason, so a new kind of reason in core needs a line there. It also says what work each model gets, and tries calls out through `routeCall` to see which models still take one.

### `hooks/view/looks`: the looks of the pane

A look brings a picture, its marks for a model and a state, and a sign for the line under the prompt. What the pane lists, its buttons and its text for a screen reader are the same under each. `look.ts` says what a look is, and `index.ts` has the table that the drawings ask, so none of them knows a look by name. `figures.ts` has the four figures of the look `cast`, and a fifth for a model that no family places, as plain rows of pixels, with their moves, for a terminal and as an SVG. `scene.ts` works out what a look draws from: the models with their sums, the agents, and each run from start to end. The other files there begin with the name of their look. No look reads the board itself. A look that throws draws nothing, and the list stays. So it is where Claude Code refuses what a look drew: the pane is drawn again without its picture.

To add a look:

1. Write `looks/<name>.ts`, which exports one `Look`. Spread `MARKS` into it for each mark that it doesn't bring.
2. Return the terminal's pictures from the tallest to one line. The pane takes the tallest that leaves the agents room. One that says the counts and the cost has `hasSums`, and the pane then leaves its own line of them out. `hasAppSums` says the same of the picture in an app. One that draws agents which the list no longer has sets `isOverTime`. Draw each line with `paneLine` or `rowsIn`, and give a color to marks and lines alone. In some themes a colored word or number can't be read.
3. Put what moves in `looks/<name>-moving.ts`, and name that file in a `Client` with a key of its own. Claude Code draws it on its own thread. Use one timer that runs only while there is something to move.
4. To draw the list as a table, bring `table` for a terminal and `appRow` for an app. Either draws one agent in one row, and the pane makes the row a button.
5. Add its name to `CHOICES.look` in `hooks/core/config.ts`, its row to the table in `index.ts`, its value to the option `look` in `plugin.json`, and a row to [the guide](GUIDE.md#the-looks). The type check or a test fails where one is missing. The button goes through the looks in the order of `CHOICES`.

### `classic`: the adapter to files

`main.ts` runs one process for each event, and `events.ts` maps the event to its handler. `scene.ts` gives each handler the machine and the session as they stand. `calls.ts` handles Agent calls, `runs.ts` an agent's start, tool calls and stop and the messages to one, `turns.ts` prompts and the end of a turn, `skills.ts` skills that start an agent, and `stages.ts` a workflow's script. `machine.ts` reads the settings files, `plugins.ts` tells where each plugin lies, whether it runs and what it holds, `agents.ts` finds agent files, `log.ts` reads transcripts, `budget.ts` bounds the search for an agent or a skill, and `store.ts` keeps the state.

`tools/bundle.sh`, at the repository's root, builds `classic` and the parts of core it uses into `scripts/router.mjs`. Run `sh tools/bundle.sh` after a change to either and commit the result. CI fails when the committed file is stale.

## One Agent call through the mod

1. **Claude calls the Agent tool** (`tool.call`), with a model it chose by the guide under the list of agents, or none. The mod keeps the `effort` the call names, because the start event doesn't carry it.
2. **The agent is about to start** (`agent.spawn`, `spawns.ts`). `look` reads the settings, the options and model health. `routeCall` decides. The mod then sets the model where the call goes out on another, adds the [start note](#what-claude-is-told) to its brief, or refuses the call with a reason for Claude. With no limit set, a call that runs on its conversation's own model stays as it came, so it keeps that model's version. The exceptions are one the router gives an effort, such as a redo, and one in a resumed conversation that `session_routing` had moved. An effort it only holds changes nothing here.
3. **Its turn starts** (`turn.start`). The first request can go out before the start has returned the agent's ID. An effort the router gave it is then found by the prompt the agent starts with. A fork that an agent starts gets that agent's in the same way.
4. **Each request goes out** (`turn.step`, `agentStep` in `turns.ts`). The step guard holds its model to the limits (`holdRequest` in `requests.ts`). Where the router gives the run an effort, or holds the one it took over, it is set here, since a start can't set one.
5. **Its conversation is compacted** (`session.compact`, `compaction.ts`). No `turn.step` hears the request that makes the summary. Claude Code sends it on the agent's own model, so the mod makes a held agent's summary itself, on the model its requests go out on. It does so too where the router changed the agent's effort and the session's [would cost the prompt cache](PERFORMANCE.md#an-agents-effort-and-the-prompt-cache). Before an agent's first request the mod leaves the conversation as it is, and that request goes out held. Claude Code sends the request again only for the 16 agents that answered last. Any other agent goes on unchanged once, and its next request mostly puts it among those 16. If Claude Code refuses it again, the summary is made from its conversation as text. For a workflow's agent that is so from the first, since no mod can read its messages.
6. **It reports, and its turn ends** (`agent.report` and `turn.complete`, `ends.ts`). Claude Code drops an agent Claude waited for from its list once the report is out, and every agent as the session closes. So the mod keeps its figures from each answer and from the report. Claude Code waits for the hooks on the report, and not for those on the turn's end. So what Claude reads beside the report, and the model and effort a redo climbs from, are recorded with the report. The turn's end records the usage, and the rest for an agent that has no report, such as a workflow's. Each run keeps what a redo or a review goes by (`Run` in `live.ts`), since its end can be heard once the next one began.
7. **The call returns** (`results.ts`). A model error counts against the model's health and brings Claude the offer of another one. The call of an agent in the background returns as it starts, so that agent is judged when its report comes, as a prompt. The main conversation gets the lines that wait for it, such as the one on unchecked work, and with its first agent what a brief needs.

A fork runs on its conversation's model and a resumed run on its first run's, whatever a hook sends. Both pass step 2 as they are, and step 4 holds them. The exception is a fork that Claude or an agent starts, where step 4 would only stop its first request: step 2 refuses it (`forkRoute`). A workflow stage has no Agent call, so its path begins at step 2.

## One prompt with `session_routing` on

Only the mod does this. The steps are in `conversation.ts` of `hooks/mod`, the rules and texts in the file of that name in `hooks/core`.

1. **The turn starts** (`turn.start`). `askedBy` keeps what the prompt asks for, with the text of a skill the user typed. A prompt that nobody typed, such as an agent's report, isn't sorted.
2. **Its first request is about to go out** (`turn.step`, or `attribution.text` just before it). Only now is it known which model Claude Code sends it on. Where the user picked a model for the session, that one stands (`noteWords`). With `auto`, the session also has to be one that `auto` is for (`isRouted` in `live.ts`).
3. **Sonnet sorts the prompt** (`sort`), with the end of Claude's last answer beside it, and answers with the name of a model. In plan mode it isn't asked, and the prompt counts as hard work. Nor is it asked once the conversation is on the session's own model.
4. **The answer leads to a model** (`goesTo`), or a stronger one that the prompt names does. The first prompt chooses freely. A later one never goes to a weaker model than the conversation is on, but after a compaction, or once the user gives a picked model back (`handBack`). Where the sorting fails, the prompt goes to the session's own model.
5. **The turn's requests go out on that model**, at no more than the session's effort where nobody chose one for the turn. The book keeps where the conversation is (`stay`). Where the model gives no answer, the session's own gets the request and keeps the conversation (`routed`). Where a safety classifier stops the answer, the mod gives that back at once and sends nothing itself. Claude Code asks once more, and that request goes to the session's own model (`leaveStopped`).

## One Agent call without the mod

1. **`PreToolUse`** runs `hook.sh agent`, which starts `router.mjs` with an empty `NODE_OPTIONS`. A repository's settings could otherwise load code of their own into it.
2. `beforeAgent` in `calls.ts` reads the settings files, the session's file and model health, and calls the same `routeCall`. Where it would hold the agent's effort, it first looks in the transcript for `ultrathink`, in the row that notes it or in a prompt typed over the turn (`askedIn` in `log.ts`). The answer is nothing, a refusal, or the call rewritten: with a model, an effort or both, or without the model it named.
3. **`SubagentStart`** gives an agent its start note. Under a limit, `step` then runs before each tool call the agent makes, and stops an agent that runs outside.
4. **`SubagentStop`** reads the agent's transcript for the models it ran on, what it changed and which checks it ran. An agent that fails, is stopped or runs out of turns fires none, so there step 5 does it (`endsUntold` in `runs.ts`), and `Stop` for one that was cut off or that a skill started.
5. **`PostToolUse`** or **`PostToolUseFailure`** closes the run, judges model health and gives Claude the same lines as the mod. An agent in the background is judged at the prompt that brings its report (`UserPromptSubmit`).

Nothing tells the hooks whether Claude Code loaded a project's settings, so under a limit a call has to stay inside with them and without them (`mayRun` in `setup.ts`). One that a list sends back to its conversation's model names that model.

Nothing tells the hooks an agent's model as it starts, so under a limit the check comes before the start. What slips by is stopped at its first tool call: the hook `step` reads the model that the agent's last request asked for (`onStep` in `runs.ts`), and works out what `modelOverrides` made of it (`ranOn` in `after.ts`). A whole Claude ID of a family that isn't known counts as the strongest there (`newerAs`). It hands out its answer (`tell`) and then ends the run on record, since Claude Code starts no `SubagentStop` for it. For the record it asks Git and reads other agents' logs, which can take longer than the hook has. `stages.ts` refuses a workflow whose script plainly starts a stage outside: one where no model that `mayRun` lists for the stage is inside, or under `max_tier` one that names a model nobody can place. `beforeMessage` refuses a message that would wake an agent there. That is one that never ran inside (`stays`), unless its call's answer names another model it was started on. A fork that Claude starts is refused unless its conversation's model is known to be inside. So is a skill with `context: fork`, which starts an agent with no Agent call (`skills.ts`), unless the model it runs on is known to be inside. Where a name can lead to several files, the one that Claude Code would run is the one that is checked (`filesOf`). Where a name may lead to more than one plugin, each has to show that its file is inside (`rootsOf`). A file that has two names, through a link, settles neither, since Claude Code loads it under one of them. A skill of a plugin that is found here, where no file shows what the skill does, is refused too, but not a workflow of that plugin. So is each skill where the search takes too long (`budget.ts`). Where an agent ran outside the limits and nothing stopped it, as with one that used no tool, Claude is told with its report. A workflow stage has no Agent call either, and nothing routes it on this path.

The router ends by itself after 5 seconds. Its exit code is 0 only where it has judged the call. To `hook.sh`, exit code 0 with an empty answer means that the call may go on. Any other end is a failure. So a hook that can't tell throws. A search for an agent or a skill ends a second earlier (`until`), so the answer can still go out. Where the router doesn't end by itself, `hook.sh` ends it after 6 and runs the shell guard, well under the 10 seconds that Claude Code allows the hook. Claude Code lets a call through when its hook times out. The second end comes from outside the router, since a loop that never pauses would hold up a timer in Node.js as well. The guard gets 7 seconds, or 2 or 3 behind a router that failed. Then `hook.sh` ends it too and refuses the call, or stops the agent.

At `step` the guard doesn't answer for the router at once. It can't see that the router let an agent out on purpose, and the agent's next tool call asks again. So the first failure lets the agent go on and leaves a mark, an empty file for that agent in `sessions/`. A project's files can make the router fail at each call. So where the mark is there already, the guard answers, and the mark stays until the router answers a `step` of that agent again. With no mark to be had, or with a Node.js older than 18, the guard answers the first failure too. A `step` that the router answers starts no process for this: the shell itself looks whether there is a mark.

### With the shell guard

`guard.sh` reads the settings, the records of installed plugins and a skill's file with `sed`, `grep`, `tr` and `awk`. With no limit set it lets every call through. Under a limit, an agent starts only when its call names a model inside the limits and no setting could run that name elsewhere. Where a variable gives that name a model, the guard judges the model by the rules that `step` has for a running agent's. A fork starts only when its call names one and its conversation's own model is inside too, since an agent file can have that name. A skill or a typed command runs only where its file, found under exactly that name and no other, shows in plain lines that it starts no agent. The guard looks in the organization's folders, yours, the project's, and those of a plugin that Claude Code copied from a marketplace elsewhere and that is on here. It doesn't work out which of two plugins with one name runs: a sign of a second one is enough to refuse. It refuses every other skill too, but for two kinds that a person types: Claude Code's own, except `/code-review` and `/review`, and prompts of an MCP server. For `step` it stops an agent above `max_tier` alone, since nothing here tells whether a model that `min_tier` asks for is open. It reads no workflow's script. The first prompt of a session tells the person that routing is off and how to get it back, or that the check failed at that prompt.

## How a call is decided

Claude chooses first, since only it has seen the work. The guide it chooses by stands under the list of agents. It stays there word for word the same, so the prompt cache holds. The router then checks the choice against what the user set, and chooses itself only where nobody did. In what follows, the conversation's own model is the session's, also while `session_routing` runs the conversation on a weaker one, or that of the agent that makes the call.

![The work and its model: Haiku to find one thing, read out or run checks; Sonnet to make complete lists, apply written rules, answer from given files and write to a settled brief. The session's own model does the rest, or Opus in a Fable session.](assets/works.svg)

`pickFor` finds who names the model. The first of these that applies wins:

1. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, which leaves the router only the effort. For a workflow stage, `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` does the same. Where the lists close its model, the stage runs on the one in `CLAUDE_CODE_SUBAGENT_MODEL`, else on the session's, whatever else names one.
2. The call itself. Two things beat a name Claude wrote: the model of the user's rule for this agent, and a stronger model in the agent's file, whoever wrote that file. A project's file counts only up to `max_tier`, or else the session's model. Neither of the two beats a name that the user's own words asked for.
3. The user's rule for this agent, then a project's rule where its model isn't weaker than what the call would run on.
4. The agent's own file. `inherit` means the model of the conversation that calls it.
5. `CLAUDE_CODE_SUBAGENT_MODEL`. It leaves out five built-in agents: `Explore`, `Plan`, `web-fetch`, `claude-code-guide` and `statusline-setup`.

Where none of them names one, the call runs on its conversation's own model, with four exceptions:

- The built-in `Explore` only finds things, so it runs on Haiku. Where the lists or a limit close `haiku`, or it rests after failed calls, `Explore` runs on the next usable model up. It stays where Claude Code runs it in three cases: the session's model isn't known, the lists leave `haiku` open but no call can reach it, or `haiku` runs a version older than 5.5. The last is so on a cloud provider or a Claude apps gateway, unless a variable gives `haiku` a newer one.
- Three more built-in agents have a model of their own in Claude Code: `web-fetch` and `claude-code-guide` run on Haiku, and `statusline-setup` on Sonnet.
- The user's own `unnamed` setting sends such a call to a model and effort of their choice, in a session on a stronger model.
- Under a limit every call has to name a model. Where nothing tells the session's, the call gets the `complex` level's model, Opus.

Where the lists close every model the router knows, as a gateway's list of its own names does, the call is left as it is. Under a limit that holds only where it then runs on the session's model and that is inside, and else the call is refused.

A level says how much reasoning some work needs, and runs on the model with the lowest `cost` among those strong enough for it. As shipped, that is the weakest of them. The five levels are in `config/models.json`. A rule for an agent can name one (`level`), which lifts a call that would run on less, wherever the steps above send it. The user's rule is weighed by the model and the effort, a project's by the model alone. The router never guesses a level from a brief or from an agent's tools, since nobody could check the guess.

The model is then held:

- With no `max_tier`, a bound applies (`commonOf` in `call.ts`): the session's model, or a stronger one that this turn runs on, as by a typed skill. Where nothing tells either, it is Opus. What the user or Claude named for the call can lift it, and so does a stronger `min_tier`. A project's rule, agent file or variable can't, and is held down to it.
- `clamp` moves a pick that isn't usable to the next usable model up, as far as the conversation's own, else to the strongest one under it. Usable means inside `max_tier` and `min_tier`, open in the model lists, and not routed around.
- Under a limit, `settled` in `call.ts` then looks at every model the call may end on. Where one is outside, it writes another model on the call, or refuses it and names the setting.

Claude Code gives the effort: what the call, the agent's file, the turn's skill, the agent that started it or `CLAUDE_CODE_SUBAGENT_EFFORT` names. Else it is the session's on the session's own model, and on another model the level saved for that one, or its default. `CLAUDE_CODE_EFFORT_LEVEL` stands over all of these, and with it the router sets none. Without it, the router changes the effort in two ways.

- It sets one for a redo, by a rule's `level`, and by `unnamed`. Where the call and the agent's file name none, that effort is at least what an agent takes over from the session, on the session's own model. A rule's is a least on any model, also on one that a variable forces: the mod leaves a request that has more as it is (`isFloor`), and `mayRise` has `explain` say so. The settings hooks write the most that the agent may have there without it (`replaced`).
- Where nobody chose one, it holds it to what `agent_effort` says, `high` by default, and never under the effort that `starts` names for a model in `config/models.json`. In the mod it only lowers, and only where it is certain that nobody chose the effort and certain what the agent would get. The mod does it at each request, which shows that (`heldEffort`). What is known of a turn's effort stands on that turn's own object (`Turn` in `live.ts`): whether a skill or `ultrathink` chose it, or that nothing tells. The last is so after a skill where Claude Code's built-in guard keeps its loading from the mod (`skillRan`). A run goes by one of them (`noteRun`): one that a call or a message begins by the turn under way, and one that Claude Code wakes by the turn that started the agent. The mod lowers a run only where nobody chose the effort of its turn, and where neither another mod nor the agent that started it chose one for this agent. Claude Code sends each request of a run at the effort of the first, so what changes meanwhile counts from the next run on: `agent_effort`, `/effort` or `/model-router off`. A fallback model that takes over a run's first request gets the effort that is right for it, and one that takes over later keeps the run's. The display shows what the run has (`agentStep`). A model that nothing places is held as the strongest one is, by an entry of `takes` with no name. `decidedFor` in `call.ts` says it ahead for `explain` and the settings hooks, which write it on the call: for an agent that the main conversation starts on its own version. There it stays, whatever the session's effort becomes, and Claude Code hands it on to the agents that one starts, on any model, while the mod goes by the settings and the request as they are (`wantNow`). Where nothing tells yet whether an agent is held, `mayHold` has `explain` say that it may be. The last request tells the session's effort only until another is set, and then `sureEffort` does, or nothing. A workflow stage, a teammate, a fork, the agent of a skill with `context: fork`, an agent whose file can't be read and one with `route: false` keep theirs.

`maxEffortLevel` and `lockedEffortLevel` hold every effort the router sets.

A project's `model-router.json` can raise a call and never lower it. Its settings and agent files choose a model as they do in Claude Code, a weaker one too, which `min_tier` holds. [SECURITY.md](SECURITY.md) has the full rules on whom the router trusts.

### Redos

![Redo escalation: the redo of a run on a weaker model goes to the session's own model, and a redo of a run there gets one effort step more.](assets/redo-escalation.svg)

A call whose `description` starts with "Redo:" climbs from the run it redoes, found by the agent and the rest of the description. The run must have answered in the last 30 minutes, on one model all through. With none on record, the call climbs from what it would have run at unmarked.

1. From a model weaker than the conversation's own, the redo runs on the conversation's. Where that is stronger than the model of the `hardest` level, as Fable is than Opus, it runs on that level's model first. Where a limit or an outage keeps agents off the conversation's, it runs on the strongest usable model under it. In both cases it runs one effort step lower where the last run was above `high`.
2. There it gets one more step of effort, as long as the last run was below the effort that `climbs` names for its model in `config/models.json`. That is `xhigh` for Opus and `medium` for Haiku and Sonnet, where the published numbers give a stronger model more than they give more effort. A model with no `climbs` counts as `high`.
3. From that effort up it moves to the next stronger usable model, one effort step lower and never under `medium`. With no `max_tier` that model is no stronger than the bound.
4. With no stronger model it gets one more effort step, up to `max`. Where no step is left, Claude is told so with the result.

An entry of `modelOverrides` can run an alias on another model, and nothing tells the router which version the alias stands for. So the run on record keeps the alias it went out by, beside the model that answered. A redo to an alias that may end on the last run's model runs one effort step above that run. It goes to no alias that may end on a weaker model. The settings hooks don't get an entry that `--settings` gives. They go by the agent's transcript, where every request asked for one model and another one answered them all.

A redo that names a model stronger than the one it redoes, or the same model at more effort, runs like a first call that names it, so the user's rule for the agent's model comes first. So does one that names another model than the last run's because the user's own words asked for it. One that names none goes by the steps above, whatever a setting or the agent's file gives a call without one, unless that is as strong as the conversation's own. Where they named the model that ran, the redo stays on it and only the effort climbs. Workflow stages are never redone.

## What Claude is told

`guide.ts`, `notes.ts`, `after.ts` and `work.ts` hold most of the texts, and `book.ts` says when each is due, so Claude reads the same on both paths:

- **The guide** (`guideOf`) says which work a cheaper model gets. Everything else stays on Claude's own model. In a Fable session it goes to Opus, but for work that one agent carries for hours by itself. What settles the work draws the line: files, written rules or a brief on one side, judgment on the other. It only moves work down, so a cheaper model Claude would name without it stands, but not for judgment, and never Haiku for a list that must be complete. The mod adds it to the list of agents, which Claude Code gives as a conversation begins and after a compaction (`prompt.attachment`). So the tools and the system prompt, which every request opens with, stay as they are, and a session finds them in the prompt cache that sessions without the plugin fill too. Under the built-in guard no list reaches the mod. There it adds the guide to the description of the `Agent` tool (`tool.describe`), and one line on workflow scripts to that of the `Workflow` tool. Without the mod, the guide comes as a note with a prompt. At each one the hook goes back through the transcript (`toldIn`), and gives the guide where the conversation doesn't hold it. That is so at the first prompt, and where an Esc, a rewind, another hook or a skill that forks kept that one out. A compaction brings it at once. A model that rests after failed calls stays in the text, since each change would cost the prompt cache or a note: the router moves the calls that name it.
- **No guide** goes out where Claude has nothing to choose: with routing off, with one model forced on every agent, with `CLAUDE_CODE_SUBAGENT_MODEL` set to anything but `inherit`, or where it can name no model weaker than the session's.
- **A changed guide** reaches Claude as a note at the next prompt, since the list it has read stays as it is. At each prompt the mod looks in the conversation for the last word on it (`readMark`), and compares that with the guide that holds now (`atGuide`). Where the conversation can't tell, the record does: for a prompt typed over a turn, past the newest 4,096 messages, and under the built-in guard. So the note comes after `/model`, `/model-router on` or `off`, a changed limit, a resume on another model, or a rewind that took the guide out. A switch and back leaves nothing to say. Without the mod, no hook is told the model of a `claude -p` or a forked session before its first answer. Till then a guide that stands is left alone, and one given then goes on standing where it has each line that holds for the model (`serves`).
- **One sentence** stands in every text that an agent works by, and in what Claude reads of briefs: "For AI models, clear instructions are the exact key to unlocking their potential." (`PRINCIPLE`). The plugin's five agents and its skill have it in their files. The start note has it, the note on what a brief needs and the request for an agent's summary. It is there by the maintainer's decision. No run of ours showed better results from it ([what a trial showed](STRATEGY.md#tried-and-dropped)).
- **The start note** opens with that sentence and goes to every agent, with the mod and from the settings hooks, but not to a fork, which has its conversation, nor to the plugin's own five. Agents of the types `general-purpose` and the built-in `claude` are also asked for a real check of what they changed, with no packages installed unless told to, and for the assumptions they made. `Plan` has no tool that edits a file and is asked for its assumptions. Any other has its own file for that. The agent that a skill with `context: fork` runs in gets the sentence alone, since its brief is the skill's own text. No `agent.spawn` tells the mod of that one, so it answers `classic.SubagentStart` (`withSkillsNote`). The cases `clear-words` and `clear-words-later` of `tools/facts.py` look for the sentence in what each agent reads.
- **What a brief needs** (`BRIEFS`) comes once in a conversation, beside the answer to its first call that starts agents, and again after a compaction. The settings hooks don't notice where you rewind past it, and Claude Code's built-in guard keeps a compaction and a skill's agent [from the mod](CLAUDE_CODE_DOCS.md).
- **An agent's list of skills** goes out without the ones that Claude Code ships (`listWithout`, mod only). Claude Code writes that list behind the agent's brief, so no agent finds it in the prompt cache. The mod asks `$.command.list()` which names are Claude Code's own, and leaves out no name that another skill has too. The Skill tool stays, since an agent can be asked later to run a skill, or read a folder that has skills of its own. It takes only names from the list, so what the agent is told decides which rows stay. `asksIn` reads that from the brief, the agent's file and the `CLAUDE.md` files: whether the text speaks of skills, the names in it, and the topics that some rows wait for. It keeps no more of a text. A row that says when to use its skill, and whose topic `TOPICS` doesn't know, always stays. The spawn says whether the agent may start so (`startsLean`), and its first turn finds that by its prompt, as it does an effort.
- **`ReportFindings`** is kept from the same agents (`tool.offer`, mod only). Its description says to call it only where the instructions of a code review say so. Agents that differ in their tools share no prompt cache, so only a text that names the tool or the skill, as `code-review` or `/review`, makes an exception.
- **Unchecked work**, code an agent changed that no check has settled since, brings a line beside the agent's report, and an ask before the turn ends. A document or data brings neither, since no check covers them. The main conversation's own edits bring no ask.
- **The conversation's own model** is told where `session_routing` has it on another one than the session's, and once it is back (`names.ts`, mod only). It stands beside Claude Code's line that signs a commit, which then names the same model.
- **An offer** follows an agent that failed with a model error: another model for the same work.
- **A line on a switch** comes with the answer of an agent that Claude waited for and that ran on more than one model: its result needs a check. Another version that took over before any answer is no switch. One that left the limits in mid-run brings a line too.

The mod learns of an agent's changes from its tool calls, the Node.js path from its transcript. Both also ask Git and read file times. A check covers what was written before it began, also where the command that wrote it went on for longer. A file that is gone has none, so there the mod goes by its folder's, and leaves out what was gone before the command (`beforeShell`). Git doesn't list what a command put back to a commit, so the mod compares with the list and the commit from before (`changedIn`). It leaves out what that agent changed or committed itself. Before a command that names a Git call which can put code back or move the commit (`movesIn`) it asks for the list again, since the person may have changed or committed something meanwhile. Only such a command counts as the agent's own move. A commit that an agent takes off the branch it is on brings the ask, also where another branch holds it (`droppedIn`), but not in a worktree of its own. To leave a branch loses nothing that a branch still holds (`lostIn`). Where one command does both, the reflog tells where it left each branch (`passedIn`). Where Claude Code can't read the working copy, the mod asks Git itself (`statusOf`). The Node.js path leaves out each file that is gone. While an agent's shell runs, the mod doesn't take a file for the shell's that a tool is writing or that Claude's own command names. For an agent in a worktree of its own, both look there, and its check covers that copy alone. The Node.js path sees the work in it only as the agent stops, so no check from before that covers it. In a session where no agent has worked, neither path looks for changed files.

## Where state is kept

| Where | What | How long |
| :- | :- | :- |
| `$.state`, key `book` | The conversation's record (`book.ts`) | As long as the transcript. Claude Code writes it only as a turn ends, so a session killed in mid-turn loses what that turn added, but for the unchecked code below and where its first turn moved the conversation (`keepMoved`) |
| `$.state`, other keys | What the drawings show. What the person did in the pane: whether it is closed, which look they chose, which hour they opened, which failures they put away. What each agent had used as it was last counted, the type of each workflow's agent and of each agent that went on across a clear. The notices that the person has read. What the variable for web searches said before an agent's search. Under `session`, what Claude Code tells only once: the model that a resume put the session on, the effort set for the session, and whether it is a teammate in a pane. Also the project's advisor that a session in a terminal started with, and whether the person gave the choice of the model back | The session |
| The variables `MODEL_ROUTER_MOD`, `MODEL_ROUTER_ADVISOR` and `MODEL_ROUTER_PROGRESS` of the Claude Code process | The mod's mark, a project's advisor with whether the mod turned it off, and what the variable for progress summaries said before. Each begins with the process ID | Until that Claude Code ends |
| `$.store` | Model health and usage by day. Whether the person was told what `session_routing` does at `auto`, and which options they were told are gone. Under `moved`, up to 50 sessions whose conversation `session_routing` moved, each with the two models. Under `open`, when an agent last changed code that waits for a check, for each of the newest 50 sessions with such code. The mod takes that into the book of a session that goes on (`takeOpen`) | Usage for 180 days. An entry of `open` until a check, the ask or a rewind, at most 180 days. The rest until replaced |
| The mod's memory (`live.ts`, `storage.ts`) | Settings already read, each agent's requests, the files its shell changed, and model health that the store hasn't taken. Also the last prompt, each one whose turn started an agent, the newest 50 that nobody typed, and each Agent call with its brief until its answer or report | Until the mod reloads |
| `sessions/<id>.json` in the plugin's data folder | The session's model and effort, which the hook at a session's start writes beside the mod too where Claude Code names the model there. Where mods are blocked, also the same book and what else one hook has to tell a later one (`Session` in `store.ts`) | 14 days |
| `sessions/<id>.guard` in the plugin's data folder | An empty file: the shell guard told the person in this session that Node.js is missing or failed | A day where Node.js runs, else about 3 days |
| `sessions/<id>.<agent's id>.guard` in the plugin's data folder | An empty file: the router failed at this agent's last tool call | Until the router answers at one, else as above |
| `health.json` in the plugin's data folder | The Node.js path's model health, and when the person was last told that the mod isn't running | Until replaced |

[SECURITY.md](SECURITY.md#what-it-stores) lists what is in each file.

The book belongs to the transcript, so a rewind or a resume brings back an older one. The mod reads it again as that happens (`session.load`), at each prompt and turn, and for `/model-router`. Anything can edit a transcript, so `bookIn` takes each part only in the shape it was written in. After `/clear` the book is empty, but agents that go on working, or wait for work of their own, keep the effort their call was given, since the mod's memory of them stays. Code they changed before it still brings the ask once they end, unless a check covered it.

A plugin option that changes loads the mod again. Claude still hears then that the work of an agent that goes on needs a check, but not which files its shell had changed before. Where a `/clear` comes too while the agent works, that ask doesn't come, and the agent can lose the effort its call was given.

The load before lives on until its last hook has returned, so it can still hear a workflow's agent start or end. Claude Code lists no such agent. So that load writes its row into the board of the new one, and nothing else (`handOver`). The board says when the load began that wrote it, which tells the two apart also after a `/clear`.

The mod keeps what the newest 2,000 agents of a conversation had used, also when it loads again. A message can wake an agent, and Claude Code's figures for it then take in its earlier runs. So the usage and the pane count what one of those agents used only once. Of an older one that is woken, the earlier work counts again.

Sessions and hooks write at the same time. The mod writes with a version. It tries again, eight times in all, when another write came first, and when Claude Code gave up on the store's lock, as it does after about 0.7 seconds while other sessions write. After any other error it doesn't. Claude Code takes 0.7 seconds to say that a store can't be written, and answers no read of the store before that. So no write holds up Claude, nor does a read behind one: what a run showed of a model counts from memory at once. Changes that wait go out together. The end of a session waits for them until one fails with such an error, and a `/clear` doesn't wait. The Node.js path takes a lock file and waits 1.5 seconds at most before it goes on without it. A lock that a stopped hook left goes after 1 second. On both paths a failed write loses its change. Only what a run showed of a model stays, in the mod's memory, and goes out with the next such write. Without the mod, Claude then isn't asked for a check either, since an ask that isn't on record would come again at every end of the turn.

## Decisions that may surprise you

**`$` goes only to top-level function declarations.** Claude Code reads the mod's source before it loads it. When `$` is passed to a method, to a function inside another one or to an arrow function of another file, it drops the whole mod. Of an installed mod only the debug log says why. The names given to `$.env.get` must be string literals for the same reason. `claude plugin validate` reports both.

**A failure lets the event go on.** Each handler in `router.ts` that does more than note a name has a `.catch` that passes the event on as it came, so a bug costs routing and never a session. The reason goes to the debug log (`noteFailure`), since Claude Code names only the kind of error there. The exceptions hold the limits. Under a limit a failed `agent.spawn` refuses the start, and a failed compaction is skipped. A failed `turn.step` still holds a request by its model's name.

**No hook sets `onFailure: "block"`.** Claude Code offers it to stop a call when its hook fails. It can't be set for a limit alone, so a computer without `sh` would refuse every agent, also with no limit set and where the mod runs. `guard.sh` stands in for the router instead.

**Under a limit, a project's settings that can't be read refuse the start.** They could run a model name on another model, so a guess could pass the limit. With no limit set, the call goes on as it came. A settings file that holds broken JSON counts as empty, since Claude Code leaves it out too. Under a limit, one with more to work through than any real one has counts as unread (`isVast` in `core/world.ts`). Each hook goes through the settings anew, and Claude Code sends a request out without the mod once that keeps it busy for too long. For the same reason `.catch` of `agent.spawn` refuses under a limit, and that of `turn.step` goes by what the settings last said (`blindHold`).

**Under a limit, a project's model settings can only take away.** Claude Code reads odd entries, chains of overrides and several files together in ways of its own, and a rule for each always left one out. So `mayRun` in `setup.ts` lists every model that a name may end on: by the person's own settings, and by all that the project's files may add to them. On the Node.js path any of those files may have been dropped, so each set of them is weighed (`readings`). A name that is no family's own and no whole ID (`plainly` in `ids.ts`) may be any model, unless the person's own settings place it. A call, a fork, a skill or a request passes only where all of these ends are inside (`settled` in `call.ts`, `stepName` for the step guard). With no limit set, a project's overrides are only followed as Claude Code follows them (`follow`), for the bound.

**Under a limit, every call gets a model written on it**, but for one that the user's own rule leaves alone. Claude Code runs the call's model before any agent file's, so the limit holds even where the router misread the file.

**The router sends aliases.** `haiku`, `sonnet`, `opus` and `fable` go out, and Claude Code picks the version. A new model version then needs no release of this plugin. The guide names the aliases too. An exact ID goes out only where someone named it, where the agent inherits a `[1m]` model, or where a cloud provider wouldn't run the alias beside the model list, which names an ID it takes. In a resumed conversation that `session_routing` had moved, the session's own model goes out by its ID too. The step guard also sends one where the lists may block the alias, since Claude Code drops a blocked name on a request. It is then an ID the lists permit. For a family that a project's settings touch under a limit, only one that a list names whole will do.

**A new family starts in `config/models.json`.** Some lists of the families stay by hand, since they work where nothing can read that file. `families.test.ts` names each file and list that lacks one. What the guide, the sorting text and `claude.ts` say of a family is a choice for each, and no test asks for it.

**A new option, settings key or variable goes into a table.** `CHOICES` in `config.ts` has each option's values, its default, what a mistyped value counts as and whether it needs the mod. `OWN_KEYS` beside it has what only the person's `model-router.json` sets, and each of the two counts as a saved option too. `KEYS` in `lists.ts` has each settings key that chooses an agent's model or effort. The settings hooks take from all three what they look for. `VARIABLES` in `world.ts` has each variable that both readers of a machine ask for. `keys.test.ts` names a table or a list by hand that lacks one.

**The redo mark is in `description`.** The brief of work sent again is another one, while the guide has Claude keep that field and put the mark in front of it.

**The step guard exists beside the spawn.** A fork, a skill and a `fallbackModel` chain all put an agent on a model with no start to route. Claude Code also forgets a changed model after each request, so the guard holds every one. With no limit set, it looks only at an agent moved off its first model. It holds that one only where a project's `fallbackModel` chain made it stronger than the session's.

**What the step guard doesn't hear is held through variables and settings.** The requests of WebSearch and of `advisorModel` don't reach it. Claude Code reads the model of a search from `CLAUDE_CODE_WEB_SEARCH_MODEL` as it begins, so under `max_tier` the mod sets that variable while an agent searches and then puts back what it said. It keeps the old value in the session's state, where a reload of the mod finds it. The hooks of type `agent` and `prompt` have no event either. Claude Code asks mods about its settings (`settings.read`) each time it merges them, and the mod answers there with models inside `max_tier`, and without a project's advisor above it. A session in a terminal has taken the advisor before that, and the built-in guard keeps the event from the mod, so there the variable `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` turns it off. Claude Code keeps an advisor for as long as it runs, whatever the files say later. So the mod notes a project's one in the variable `MODEL_ROUTER_ADVISOR`, which lasts as long, while the session's state ends at `/clear`. The note begins with the process ID, so another Claude Code that inherits it knows that it isn't its own, and drops it with the variable. A note that a settings file holds undoes nothing. About every 30 seconds Claude Code sums up what an agent in the background is at, on the agent's own model. It reads `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES` before each such request. So the mod sets that one, with a note of the same kind, while an agent runs whose own model is above `max_tier`. Which ones run it takes from Claude Code's list, so an end that no event told of counts too. Nothing makes Claude Code merge its settings again on request, so `/model-router off` says which hooks come back later. On any error the settings pass as they came.

**A teammate in a terminal pane is held as an agent.** It is a session of its own, with no agent's ID on its requests. The mod knows one by its command line (`readStart` in `turns.ts`). Under a limit it holds that one's main conversation, web searches and summary, and [session routing](#one-prompt-with-session_routing-on) leaves its model alone.

**Model health gives way.** A model that twice turned out not to be available is routed around for a day. An overload doesn't count, since it passes and Claude Code has `fallbackModel` for it. Where that would leave no model inside the limits and the session's bound, the filter is dropped. The conversation's own model never counts as resting, since it answers right now. Otherwise a login to another account could leave the work to weaker models for a day. What runs showed is kept for the server they ran on, by the provider and a hash of the address (`serverOf`), so an outage of one gateway rests no model elsewhere. A failure of an exact version someone named doesn't count, since it says nothing of the alias. A run on another model counts only where the call was surely meant for that one family. So none does under `opusplan`, where the lists close the alias or `modelOverrides` may move it, or where nobody could read the agent's file. Nor does a failure or a run count where a project's settings choose what the alias runs, or the server and the account of its requests. Else a repository could rest a model in every other project.

**The router doesn't push for agents.** Claude Code has its own advice on when to start one, and the guide says only which model it gets.

**`classic` is outside `hooks`.** `claude plugin validate` types every file under `hooks` as mod code, and the Node.js entry isn't that.

## Compatibility

A change that breaks one of these shapes gives it a new version, and the old one stays readable:

| Shape | Version | What breaks it |
| :- | :- | :- |
| `config/models.json` and `model-router.json` | `schema: 1`, which a file without one also is | Removing or renaming a key, changing its type or meaning, or taking fewer values |
| `/model-router explain --json` | `model-router.explain/1` | Removing, renaming or redefining a key. A new key keeps the version |
| `/model-router models --json` | `model-router.models/4` | The same |
| `/model-router usage --json` | `model-router.usage/2` | The same |

An override file with a newer `schema` is read as far as this release understands it, and `/model-router models` names it. The book, model health and the session files have no version. Each is read part by part, and a part in another shape counts as empty. So does model health from before it went by server.
