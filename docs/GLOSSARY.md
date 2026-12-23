<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="ARCHITECTURE.md">Architecture</a> &nbsp;&middot;&nbsp; Next: <a href="SECURITY.md">Security</a></p>
<!-- End of page head. -->

# Glossary

The project's own words, and the code behind each.

## The plugin

**Agent rule**: a rules file's `model`, `level` or `route: false` for one agent (`registry.Rule`). A project's rule only raises.

**Allowlist**: the registry models `availableModels` and `deniedModels` leave open, from the settings layers the mod sends (`allowlist.Allowlist`). A name outside the registry is blocked when no `availableModels` entry is the name or a prefix of it that a hyphen ends, or a `deniedModels` entry is the name or a prefix of it that a hyphen ends (`Facts.blocked`); a match the docs don't settle, such as one in letter case alone, leaves it in doubt (`Facts.doubtful`).

**Call**: one request to start an agent: a subagent, a teammate or a workflow stage. Its key hashes the agent type and the prompt (`calls.identify`).

**Cap**: the `max_tier` option. Every model the router writes is at or under it (`Registry.clamp`, `router._within`), and the cap uses the family an alias runs where `ANTHROPIC_DEFAULT_<FAMILY>_MODEL` points it at another. A real fork runs on its conversation's model whatever is written. A force or workflow pin above it refuses the spawn, unless managed settings set it, or couldn't be read and no project's settings set it (`router._outside`). A model ID the registry can't place in a family gets the pick in its place.

**CLI**: `cli.main`, the one command line every hook and skill runs through. Hook commands read the hook's JSON on stdin; `policy`, `models`, `explain` and `usage` serve the skills, and the first three take the plugin's options as flags (`cli.py`).

**Deadline**: the seconds (`deadline` in `scripts/model-router.sh`, 6) a watched hook may run under a `max_tier` or a `min_tier` before the launcher kills it and prints the refusal itself, for `pre-agent`, `pre-skill` and `user-prompt`.

**Decision**: what `router.decide` returns for a call, keep or rewrite, with model, effort, level, source and reason. The repeat guard can turn a rewrite into a deny.

**Delegation**: the `delegation` option, `strict` (the default), `on` or `off`: whether the mod gives Claude the delegation note and, under strict, then refuses its work calls, once the main conversation has moved a lot of text since an agent last started or the turn began (`settings.Settings.delegation`, `hooks._DELEGATE`). Only while routing is `auto`, and not in a session that runs as an agent (`--agent`, or a teammate in a pane of its own).

**Delegation note**: the text the mod adds to a work call's result when the main conversation's own calls have moved 100,000 characters since an agent last started or the turn began. One call counts for 4,000 at most, and under `strict` the note comes again at each further 100,000. Once one of those calls has edited a file or run code, it comes at 200,000 and, under `strict`, each further 200,000 instead. It comes once `briefs.json` records it (`hooks.mod_delegate`), or whole once two asks found no answer or a busy lock. A held note can also come with an Agent or Workflow result. It leaves out the table once the session has had the table for its model. Below that line the session gets no push to hand work off. Under `on` it comes once per session (`hooks.DELEGATE_AFTER`, `hooks.DELEGATE_AFTER_ACTED`, `hooks/router.ts`). It says this session coordinates and agents do the work, gives the table of which model and effort fit which work, and ends with two sentences on briefs (`hooks._delegate`). A delegating session gets no note at its start. One that never gets the delegation note (`delegation` off, the force pin, or a session that runs as an agent) starts with the table and the brief sentence instead. Each one writes a `gate` ledger row of kind `delegate`. A background agent's report that arrives between turns starts a turn.

**Done record**: a task's latest finished run, in `done.json`, which a redo climbs from (`calls.last_run`).

**Edit record**: a session's entry in `edits.json`: its agents' unchecked edits, the writes a file tool made, the agents a disk scan covered, and the lines waiting for the main conversation (`edit_record.EditRecord`). The Stop check and the report note read it, and each write to it goes through `edit_record`.

**Exact ID**: a full model ID or `[1m]` variant the call or agent names, kept while its family is (`spawn.exact`). The hook leaves it unwritten only where the call names it, or an agent file in the user's own folders sets it while no cap, floor or session's model is known (`spawn.kept`); otherwise it writes the alias, and the mod sends the exact ID.

**Fallback path**: `PreToolUse` on `Agent`, which rewrites `model` and `effort` through `updatedInput` for a call the mod didn't mark (`fallback.route`).

**First-call table**: the table of models and efforts and the Workflow sentence, which the settings hooks add to the result of the main conversation's first Agent or Workflow call when the session has had neither it nor the delegation note (`hooks._unmodded`), claimed once under the `briefs.json` lock. It comes once per session, and once more after a model switch that changes it or a compaction (`hooks._retable`), and each time writes a `gate` ledger row of kind `table`. Without the mod the first edit call can bring it too.

**First-run line**: the strongest model a call that is no redo runs on. It is the strongest trusted usable model under the session's model, held under `max_tier`. The user's own choices raise it: a model the prompt asked for, the user's rule, an agent file from the user's folder, or `CLAUDE_CODE_SUBAGENT_MODEL` from outside the project. There is none when the session's model is unknown or the model under it is the registry's weakest, so a Sonnet or Haiku session has none (`router._first`, `Facts.session`, `Facts.asked`). A review, a design, a teammate or a workflow stage that names a model (`router.judges`), and this plugin's `architect` and `reviewer`, get no line. The table's rows end at the line, with a row above it for a review or a design (`spawn.first_top`).

**Floor**: the `min_tier` option, the mirror of the cap. Every model the router writes is raised to it, at the same level and effort (`Registry.available`), using the family an alias runs. A force or workflow pin below it refuses the spawn, unless managed settings set it, or couldn't be read and no project's settings set it. A model ID the registry can't place in a family gets the pick in its place. A cap weaker than the floor wins, and the floor is ignored (`Settings.floor_ignored`).

**Headless launch helpers**: what the live probe and the live check share to start a Claude Code session: an environment with none of the person's Claude, Anthropic or eval settings, and a time limit that ends the session's whole process tree (`tools/headless.py`). Outside Windows, a SIGTERM ends the session and removes its temporary home the same way an interrupt does (`sigterm_exits`).

**Held**: what a project's file asked for that wasn't applied, with why: the decision's `held`, and `/model-router:models`.

**Intake**: telling the person's own prompt from a delivered message or a Claude Code framing (`intake.is_user_prompt`).

**Ladder**: the five levels, each a `needs` strength and an effort (`ladder.py`, `config/models.json`).

**Lagging alias**: a family whose alias runs an older model than `newest`, because of the provider and Claude Code version (`older_aliases`, less `later_aliases`), a pin, `modelOverrides` or a list. The mod sends the newest ID where it can (`Snapshot.newest_id`); where none goes out, the router's own pick moves one family up (`Registry.past_lag`).

**Launch environment**: the environment the Claude Code process `CLAUDE_PID` names started with, read by variable name on macOS and Linux, which a settings file's `env` block doesn't change (`launch.environ`).

**Ledger**: `ledger.jsonl`, one row per spawn, result, model error and subagent turn, and one per Stop-check ask, line that an agent's work is unchecked, line about what an agent's shell changed, delegation note, delegation refusal and end of the refusals (`ledger.py`). It holds no brief or description.

**Level**: lookup, standard, complex, hardest or frontier (`config.Level`). A call's level is the one its model stands for (`ladder.rung`), raised by a level floor.

**Level floor**: a rule's `level`, which raises a weaker model to that level's model (`Rule.level`, `Rule.floor`). Not the `min_tier` floor.

**Mark**: the empty file `mod-calls/<tool_use_id>` that tells the fallback the mod routes this call (`mod.routes`). Not the redo mark.

**Mod path**: `hooks/router.ts`, which sets the model at `agent.spawn`, holds each subagent request to the limits and sets the effort at `turn.step`, asking the runtime through `mod-*` commands (`mod.py`).

**Model health**: model errors and substitutions seen here (`health.py`, `state.json`). Two of either route a model around for a day, and one refusal routes around a newest ID the mod sent.

**Model swap**: a run whose model changed mid-run (`modelsUsed`). It finishes no call and isn't health evidence. The ledger keeps at most 5 model ids for it, the first and the last among them, so its note names the first model and the last.

**Order of authority**: where the model comes from, strongest first: the force pin, the workflow pin, the call, the user's rule, a project's rule, the agent, `CLAUDE_CODE_SUBAGENT_MODEL`, then the agent's tools (`router.decide`). An agent's `model: inherit` is its own choice of the parent's model.

**Outcome**: a result, failure or stop coming back for a call (`calls.Outcome`), read by one rule set on both paths (`calls.returned`).

**Override file**: a rules file: `~/.claude/model-router.json`, trusted in full, or a project's `.claude/model-router.json`, which only raises, merged over `config/models.json` (`config.build`).

**Patient write**: a state write that waits `store.LOCK_RETRY_SECONDS` more for its lock before it is skipped: clearing a pending rewrite or a launched agent, and a routing switch (`store.locked`).

**Pick**: the cheapest usable model for a level and its effort there (`ladder.pick`), as `policy` lists it.

**Pin**: a model an agent's own definition names (the decision's source `pin`), or its effort. The router keeps it within the cap and the floor; a redo climbs past it. The force and workflow pins are the environment variables that set every subagent's or workflow agent's model.

**Read-only agent**: one whose `tools` hold none of Edit, Write, NotebookEdit, Bash, PowerShell and Monitor, or whose `disallowedTools` remove them all, a `memory` field counting as Write and Edit (`agents.read_only`). The built-in Explore and Plan count as read-only too, though they have Bash, since they have no Edit or Write. A call that nothing names a model for runs at lookup on one, unless it is a teammate, and at standard on any other agent.

**Recommended setup**: a model family and the lowest effort the session that plans and delegates should run it at: Opus and Fable at `medium`, Sonnet at `high`, in `config/models.json` under `session` (`Registry.session`). A family left out is never one.

**Redo**: a call whose `description` starts with "Redo:" (`calls.marked_redo`). It climbs from its task's done record, else from what it would run at unmarked, effort first, then the model (`router._redo`).

**Registry**: the models, levels, aliases, rules and newest IDs a hook call reads (`registry.Registry`).

**Repeat guard**: on the fallback path, a rewritten call that comes back unrun passes through unchanged, or is denied with the model to use when it would run above the cap or below the floor (`fallback._guard`).

**Report note**: the line the main conversation gets beside an agent's report, when a project file changed while that agent's shell commands ran and no file tool wrote it (`gates._unnamed`). It names the files and says the report may leave them out. It comes with the prompt that carries the report, a foreground agent's result, or the end of the turn.

**Request**: the person's own prompt, read for a model it names, as in "use opus". Their own text is what stands before the first tag, opening or closing, of pasted text or of Claude Code's own tags, and after the last such tag when it closes a block, each read as a text of its own; a tag counts even without its closing `>`, and then runs to the next `<` or the prompt's end, and a backtick run next to a tag, with any blanks between, goes with it (`request._own`). A line then says how a call for that model runs; nothing is forced (`request.named_model`).

**Role agent**: one of the plugin's five agents, `model-router:scout`, `verifier`, `implementer`, `architect` and `reviewer`, each with its own model and effort (`agents/`).

**Route**: where one spawn went: model, ID sent, level, effort, source and path, in `routes.json` (`calls.Route`).

**Routing mode**: the `routing_mode` option, `auto` or `off`, set in `/config` and never by a rules file. `off` changes no call and gives no delegation note, Stop check or session check; the ledger and health still record.

**Session bound**: with no `max_tier` set, the strongest model a call Claude names or a redo runs on: the session's model, or a stronger one the person's prompt asked for this session with a sentence that starts with "use" and the model's name (`request.asked_model`) or `min_tier` sets (`Facts.bound`, `spawn.session_bound`), or one the user's rule, an agent from outside the project or `CLAUDE_CODE_SUBAGENT_MODEL` from outside the project's settings runs the call on (`router._top`), and for a redo the model of the run it redoes when that is stronger. When `availableModels` names one registry family alone, by its name or Claude IDs, a session with no model on record runs that family, since the list binds the session's model too (`spawn._one_family`). With the session's model not known otherwise, as on a model ID the registry can't place in a family, no bound is known, and a call the lists leave nothing open for at or under its model runs on the session's model when Claude Code would run it there with no model (`router._no_model`), and is refused otherwise. Every answer then passes `router._guarded`, which holds what Claude Code runs for it to no more than what runs without a project's values and, for a named model, with the lists open. An exact ID an allow list names opens its family for that ID and raises the bound for no one. The decision carries the bound it held the call to (`Decision.bound`), which the repeat guard holds a refused rewrite's re-issue to. With a cap set, the cap is the bound.

**Session check**: the once-per-session question, at the start of an interactive session below the recommended setups, that offers one, then an effort (`session.check`, the `session_check` option). Only on the mod path, and never in a session that runs as an agent.

**Session family**: the `session_family` option, the family of a session model the registry can't place, such as a gateway name (`Snapshot.placed`).

**Session floor**: on the session's own model, an effort the router sets for a main-conversation call is at least the session's (`router._session_floor`).

**Session model**: the model the conversation runs on, which a call naming nothing inherits (`session.model`).

**Session switch**: `/model-router on` or `off`, which sets routing for one session in `switches.json`, read by every snapshot of that session (`settings.switch`, `Settings.switched`).

**Set aside**: moving a `state.json` that fails to parse to `state.json.corrupt-<stamp>`, three kept (`store._set_aside`).

**Skipped write**: a state write dropped because another process held the lock past one second, or two for a patient write (`store.Busy`), counted in `locks.json`.

**Snapshot**: the registry, options, usable models, health and allowlist one hook call reads once (`settings.Snapshot`).

**Spawn**: a call starting its agent: `agent.spawn` on the mod path, `PreToolUse` on `Agent` on the fallback.

**Stand-in agent**: the definition `agents.find` returns for a project agent it can't be sure of: a file it can't read with confidence, a folder it can't scan to the end or read within the budget, one name in two files, or one name with different models in two project folders. It has no `model` and doesn't inherit, so the router picks for it as for any agent with no model. A file it reads whose `model` it can't be sure of carries `model_unread` instead. For both (`agents.blind`) the pick leaves `CLAUDE_CODE_SUBAGENT_MODEL` out. The cap rests on neither: for every call that names no model, while routing is on and a cap, a floor or the session's model is known, the router names the model on the call, for a teammate or a workflow stage too, or refuses the spawn where the lists leave no model to name (`router.needs_model`).

**Start note**: the text an agent gets as it starts, for every agent type but the built-in `web-fetch` agent, which runs no plugin's start hook (`hooks.agent_started`, `SubagentStart`). A `general-purpose` agent with `verify_gate` on gets what counts as a real check before a change is called done. The `general-purpose`, `Explore` and `Plan` agents get the ask to name what was assumed where the brief left a choice open. Every other agent gets the sentence on clear instructions alone, and the plugin's own agents get none. It goes out while routing is `auto`, and writes no ledger row.

**Status line**: the mod's one line under the prompt: mode, path, cap, floor, this session's calls, and how many the router changed or ran as redos (`report.status`, `$.ui.status`).

**Step guard**: the mod's `turn.step` hook, which holds the requests of a subagent's own turns to `max_tier` and `min_tier` whatever started the agent, and never touches the main conversation's requests (`stepHold` in `hooks/router.ts`). Two kinds of request don't reach it: a WebSearch, which the session start notice covers, and the ones that compact an agent's conversation, which the mod's `session.compact` hook holds (`compactOn`).

**Stop check**: the ask before a turn ends when an agent changed a project file, by a file tool or its shell, and no check ran since (`gates.py`, `verify_gate`). It asks for the work's own check, or for a review of work with no check to run. The main conversation's own edits bring no ask. When an agent's work comes back unchecked, one line says so beside the result, ahead of the ask (`gates.unchecked_at_return`). Guidance, never a block.

**Strength**: a model's rank in the registry, Haiku 1 to Fable 4 (`Model.strength`). A level's `needs` is the weakest strength it runs on.

**Strict**: the default `delegation` setting, which adds a refusal to the note of `on`: once the total since an agent last started or the turn began has reached the note's line, the next work call is refused until an agent starts, an Agent call fails or 5 rounds of refusals pass. Each refusal writes a `gate` ledger row of kind `delegate-deny`, and the end of the refusals one of kind `delegate-lifted`.

**Task**: a hash of a call's agent type and its description without the redo mark (`calls.task`), by which a redo finds its earlier run.

**Transcript rows**: the rows of a transcript's tail, each parsed once and only when a question needs a row it may hold (`transcript.Rows`). The gates read tool calls, results and briefs through it.

**Upstream check**: the daily CI job, `tools/upstream_check.py`, that compares Claude Code releases, the docs pages the plugin is built on, model aliases and retirements with `compat/baseline.json`. The plugin reads none of them.

**Usable**: the registry models inside the cap and no weaker than the floor, permitted by the allowlist and not routed around, weakest first (`Registry.available`, `Snapshot.usable`).

## The benchmark

**Baseline**: a way of running Claude Code without the router, in `bench/configs.json`: `defaults-plain` (no plugin, the brief alone) and `defaults` (no plugin, told to delegate, subagents on the session model). A forced-model arm such as `haiku-high` is a control: the page prints it for reference and it sets no status or rank.

**Broken run**: a run whose pass check broke, by exiting 2 or failing to start (`run.grade`). It is left out of the tables and counted in a note.

**Cost per solved task**: a configuration's total spend divided by its solved runs.

**Known answers**: the `right/` and `wrong/` answers beside a task's pass check, which a test makes the check accept and refuse.

**Pass check**: a task's script that grades a run: exit 0 solved, 2 broken, any other exit or a timeout not solved (`run.grade`).

**Rows file**: a results file, one JSON row per run (`bench/rowfile.py`). A line that is not a JSON object, a row with no task name, a `task` that is not a string or a `task_revision` that is not an integer, or a file that is not UTF-8, is refused with its file and line.

**Saturated**: a class where an exact one-sided test at 5% can't tell `haiku-medium` from `defaults`, with 10 or more runs each (`analyze._quality`).

**Task revision**: the `revision` in a task's `task.json`, an integer, 0 or more, that every task has (`run.load_tasks` refuses a task without one), kept on each row as `task_revision`. Rows on an earlier revision are left out of the tables.

**Verdict**: the router against one baseline in one class, from paired per-task resampling (`analyze.sequential`): WIN, LOSE, "no difference shown", or "no verdict" when the runs can't support one (`analyze._refusal`).
