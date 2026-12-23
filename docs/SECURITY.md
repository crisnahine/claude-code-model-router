<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="GLOSSARY.md">Glossary</a> &nbsp;&middot;&nbsp; Next: <a href="PERFORMANCE.md">Performance</a></p>
<!-- End of page head. -->

# Security

This page is for whoever decides whether Model Router may run in a company. It says what the plugin reads, runs, stores and sends, and what a repository can do to it. It also says how `max_tier` and `min_tier` are held on each path, and every known way past them. The [glossary](GLOSSARY.md) has the plugin's words, and [ARCHITECTURE.md](ARCHITECTURE.md) shows how the parts work together.

Each claim says what backs it:

- **A test** in this repository's `tests/` folder. A Python test goes by its name, a Node.js test by the word Node and its exact title.
- **Measured**: no automated test covers it. It was seen on Claude Code 2.1.357 on macOS, with a local program in place of the model.
- **Untested**: it was read in the code only.

Two probes also run the real Claude Code against such a local program. CI runs both on each supported version, on Linux, macOS and Windows. `tools/live_probe.py` covers the mod and `tools/skill_probe.py` the settings hooks. Tests: `test_validate_and_the_probes_run_the_supported_version`, `test_the_live_probe_runs_on_all_three_systems`, `test_the_probe_job_runs_the_skill_probe_on_every_system`.

## In short

- The plugin opens no network connection and has no telemetry.
- It approves no tool call. It sets the model and effort of agents, and refuses some calls.
- It stores no brief, prompt or report. It does store the short `description` of each Agent call, in plain text ([how long](#the-description-of-an-agent-call)).
- The limits hold a repository's settings and Claude's own calls. They are no sandbox. A repository whose settings Claude Code applies can run its own hooks as you, and can [turn the plugin off](#what-a-repository-can-do).
- Where mods are blocked, the limits are weaker. [Known ways past a limit](#known-ways-past-a-limit) lists each gap.
- For a rule nobody may pass, set `availableModels` in managed settings, which Claude Code itself enforces ([restrict model selection](https://code.claude.com/docs/en/model-config.md#restrict-model-selection)).

## Reporting a vulnerability

Report it privately through the repository's GitHub security advisory form ([Report a vulnerability](https://github.com/crisnahine/claude-code-model-router/security/advisories/new)). Put no details in a public issue.

## Which part runs

| On the machine | What runs | What holds the limits |
| :- | :- | :- |
| Mods allowed | The mod, inside Claude Code | Each agent's start and each request it makes |
| Mods blocked, Node.js 18 or later on `PATH` | The settings hooks, a process for each event | Each Agent call, and each skill that starts an agent, before it starts |
| Mods blocked, no working Node.js | The shell guard, `scripts/guard.sh` | An agent starts only when its call names a model inside. Nothing is routed |
| Plugin hooks blocked too | None of its code | Nothing |

- `allowManagedModsOnly` in managed settings blocks a user's mods ([mods for administrators](https://code.claude.com/docs/en/plugins/mods/admin.md#stop-user-installed-mods-from-loading)). `allowManagedHooksOnly` also blocks the hooks of every plugin that managed settings don't turn on themselves ([what runs under it](https://code.claude.com/docs/en/settings-reference.md#what-runs-under-allowmanagedhooksonly)). The table's last row follows those docs and is **untested**.
- Where the mod runs, the settings hooks stand aside. Tests: `test_it_stands_aside_for_the_mod_of_its_own_claude_code`. Node "the settings hooks are told to stand aside, and the person reads what moves agents past the router".
- Where Node.js is missing or the check fails, the shell guard answers. Test: `test_the_guard_holds_the_call_where_node_is_missing_or_fails`.
- You are told which path you are on. Tests: Node "the first prompt tells the person what a session's start would, and that the mod isn't running once a week". `test_the_person_is_told_once_for_each_session`.

## What it reads

- **Settings**: the managed, user, project and local files, and with the mod what `--settings` gave. Tests: Node "a settings source that fails counts as unread, and a file is read again only once it changed". Node "managed settings are the main file with the drop-ins over it, and one that can't be read leaves the source out".
- **The Windows policy** in the registry, through `reg`. Test: Node "Windows keeps the managed settings in the registry, the machine's over the files and the person's where nothing else is". On macOS the settings hooks also read the managed preferences, through `/usr/bin/plutil` (**untested**).
- **Environment variables** that choose a model or an effort. Test: Node "every variable the router reads is read".
- **Override files**: yours, and the project's nearest one up to the repository's root. Test: Node "the nearest project file is used, up to the repository's root".
- **Agent files**, and without the mod the files of skills and commands. Tests: Node "an agent's file is the one its offer says". Node "a skill that starts an agent is found wherever Claude Code loads it from, and runs under a limit only where its model is known to be inside".
- **Transcripts**, without the mod: an agent's own, the conversation's and up to 20 of other agents. They show which model ran and which files were changed. Test: Node "what an agent's shell changed is named beside its report, and what a file tool wrote is not".
- **The names and times of changed project files**, from Git. It doesn't open them (**untested**).
- **What passes through it**: your prompts, each Agent call with its brief, and with the mod every tool call and its result. It keeps of these only what [the table below](#what-it-stores) names.

Sizes are bounded, so a large file or folder can't stall a session. Tests: Node "a file past its limit is not read, and one read by its head is". Node "an agent is looked for six folders down, among five hundred entries, and none is guessed at past that". Node "links that lead back to their own folder end the search after five hundred entries". Node "a settings source that hangs holds one call for its time, and none after it".

## What it runs

| Program | When | Backed by |
| :- | :- | :- |
| `sh`, for `scripts/hook.sh` | At each event of a settings hook. With the mod it ends at once | `test_the_hooks_file_loads_the_mod_and_starts_each_event_the_settings_hooks_know` |
| `node`, for `scripts/router.mjs` | At each of these events without the mod. With it, once as a session opens, before the mod has set its mark | `test_the_built_file_runs_the_call`. The second case is **measured** |
| `git rev-parse --git-dir` | With the mod, once for each folder a session works in, to learn whether the repository is yours | Node "the folders are found once for each folder the session is in, and alone where Git can't be asked" |
| `git status` | Without the mod and with `verify_gate` on, after an agent ran a shell command that isn't read-only | Node "what an agent's shell changed is named beside its report, and what a file tool wrote is not" |
| `reg`, `plutil` | Without the mod, for the managed policy | See above |
| `sed`, `grep`, `tr`, `find` and other basic tools | In the shell guard | `test_a_call_starts_only_where_it_names_a_model_inside` |
| `/model` and `/effort` | With the mod, for a setup you pick in the session check | Node "a session below the recommended setups is asked which model, then which effort, and both commands run". Node "a dismissal, or an answer that is no label, switches nothing" |

- All but `plutil` are started by name, so `PATH` decides which program runs. See [what a repository can do](#what-a-repository-can-do).
- With the mod, Git's list of changes comes from Claude Code itself. Test: Node "files an agent's shell changed are named beside its report".
- The plugin's one skill runs no command, and the code that draws the pane starts nothing. Tests: `test_the_one_skill_describes_itself_and_runs_no_shell`, `test_the_files_that_draw_start_nothing_and_say_nothing_to_the_model`.
- The Stop check asks Claude to test what its agents changed. That can lead Claude to run a repository's own checks, under your permission rules as ever. Test: Node "an agent's edit with no check after it is asked about once as the turn ends".

What gets installed is source code, two shell scripts and one built JavaScript file, with no install step and no package to download: `test_the_shell_scripts_are_plain_sh_files_with_unix_line_ends`. CI builds that file again and compares it: `test_one_job_checks_the_bundle_and_runs_the_shell_scripts_under_the_shells_linux_uses`. A change to the plugin needs a new version number: `test_a_change_with_the_base_version_fails`, `test_the_version_job_runs_the_version_check`.

## What it stores

`~/.claude` stands for your Claude Code folder.

| Where | What | How long |
| :- | :- | :- |
| The conversation's transcript, under `~/.claude/projects/` (mod) | The [book](GLOSSARY.md#the-plugin): the routing switch, a model you asked for, what Claude was told, lines that wait, counts, each run, and up to 100 changed files by path and time | As long as Claude Code keeps the transcript |
| `~/.claude/plugins/store/model-router_*.json` (mod) | For each day: agent names, calls, levels, models, efforts, tokens and Claude Code's cost estimate. Also model health, the last session checked, and whether you closed the pane | A day's usage for 180 days, the rest until replaced |
| `sessions/<id>.json` in `~/.claude/plugins/data/model-router-*/` (settings hooks) | The same book, the session's model and effort, and up to 100 calls under way | 14 days after the last write |
| `health.json` in the same folder (settings hooks) | Model health, and when you were last told that the mod isn't running | Until replaced |
| `sessions/<id>.guard` in the same folder (shell guard) | Nothing: an empty file that marks the session as told | Removed by a later session after about 3 days |

What backs this:

- The settings hooks write nowhere else, and no word of a brief, a prompt or a report. Test: Node "a session writes under the plugin's own data folder alone, keeps no word of a brief or a prompt, and approves no call".
- With the mod, the briefs weren't in the plugin's records either (**measured**). Claude Code's own transcripts hold every brief.
- The days, and what each holds. Tests: Node "usage is kept by day and dropped after half a year". Node "the day's usage holds each call, what it ran on, its tokens and its estimate". Node "a flood of names is bounded, and nothing of it is lost".
- A name that isn't plain is hidden in the usage record. Test: Node "a name no table should hold is hidden wherever it is kept, and one a language keeps for itself is a name like any other".
- Changed files are bounded. Test: Node "only the newest writes are kept".
- Of a model's error only the kind is kept. Test: Node "a model is routed around on its second model error, for a day".
- The switch goes with the conversation. Test: Node "on and off switch this session, kept with the conversation, and say whether it lasts".
- Whether you closed the pane. Test: Node "a new session opens the pane unless the person closed it, by its button, by hand or by the command".
- On macOS and Linux only you can read the session files and the store: `0600`, in a `0700` folder for `sessions` (**measured**).
- The 14 days are **untested**. The files go at a later session's first prompt, so they stay longer where none comes.

`/model-router models reset` clears model health where the mod runs. Test: Node "models shows what each last ran as, and reset clears it and names what is used again". Claude Code deletes the data folder when you uninstall the plugin, unless you pass `--keep-data` ([plugin uninstall](https://code.claude.com/docs/en/plugins/cli-reference.md#plugin-uninstall)).

### The description of an Agent call

Claude gives each Agent call a `description` of a few words, such as "Check payroll export". The router keeps it so that a [redo](GLOSSARY.md#the-plugin) finds the run it repeats. **It is stored in plain text**, in lower case, beside the agent's name. No automated test checks how it is written. All of this was **measured** on both paths, except the counts, which have tests:

- **Where**: in the book, as `task` of each run under way and as the key of each finished one. So it is in the transcript with the mod, and in `sessions/<id>.json` without it.
- **How many**: the newest 40 finished runs. Test: Node "the newest runs are kept, and a task done again takes the newest place".
- **How long it is used**: 30 minutes after the run answered. Test: Node "a redo climbs from what the last request carried, for half an hour after the run answered".
- **How long it stays**: a finished run stays in the book until 40 newer ones push it out. In `sessions/<id>.json` it is then gone, or with the file after 14 days. A transcript only grows, so there each older copy of the book stays as long as the transcript.
- Claude Code writes the same description into its own transcript and into the file it keeps for each agent.

The pane also shows it, from memory. If descriptions may hold sensitive words, treat `~/.claude/projects` and `~/.claude/plugins/data` alike. Claude Code's `cleanupPeriodDays` setting says how long transcripts stay ([settings](https://code.claude.com/docs/en/settings-reference.md#cleanupperioddays)).

## What it sends

- **No connection of its own.** No shipped file holds a way to open one, and the manifest asks for no network. Test: `test_nothing_shipped_opens_a_connection`.
- **One kind of model request, through Claude Code.** Under a limit, the mod makes the summary of an agent's full conversation itself when the agent's requests are held to another model. It goes to the provider and account your session uses. Tests: Node "a held agent is compacted on the model its requests go out on". Node "a compaction inside the limits, or with none, is Claude Code's own".
- **Notes to Claude**, which go to your model provider with the conversation. [PERFORMANCE.md](PERFORMANCE.md#in-context) lists each with its size.

## Whom the router trusts

| Source | What it can do | Backed by |
| :- | :- | :- |
| Managed settings | Everything. A model they pin outranks your limits, and their model list applies alone | Node "a model managed settings pinned stays, and one the user or a project pinned does not". Node "a managed list applies alone, and without one the others are joined". Node "models are denied, and matched exactly, by managed settings alone". Node "only managed settings lock the effort" |
| You: `/config`, your settings, your shell, `--settings`, your override file | Set the limits, and raise or lower any call inside them | Node "the person's own file is taken whole, and a project ranks none of its models anew". Node "a variable is managed, the project's or the user's by the highest source that sets it" |
| Your own prompt | A sentence such as "use opus" lifts the [session bound](GLOSSARY.md#the-plugin) for the conversation. That bound applies only with no `max_tier` set | Node "a model the person asks for lifts the bound for the conversation, and one a report names does not". Node "only the person's own words ask for a model" |
| The project: its settings, override file and agents | Raise a call, up to `max_tier` or else the session bound. Never lower one, and never set an option | See the next section |
| Claude, in a call | Name a model and an effort, which are then held | Node "max_tier lowers a call and min_tier raises one, and each request is held as well" |
| Briefs, reports, pasted text | Nothing | Node "no words between the tags of a prompt lift anything, however the tags nest, close or break" |

`.claude/settings.local.json` counts as the project's, since a repository can ship one. A setting counts as the project's only where nothing higher sets it: Node "what a project sets counts as its own only where nothing higher sets it".

A repository that another user owns, and a home folder kept in Git, don't count as a project beyond the start folder. Tests: Node "a home folder kept in Git is no project, and links lead to the same folders". Node "the local settings lie at the repository's root too, in the main copy of a linked worktree". Node "a project folder that leads to the user's own files holds no project file". Node "started in the home folder, a session has the user's files alone".

## What a repository can't do

- **Set an option or lift a limit.** Claude Code takes plugin options from user, `--settings` and managed settings only ([changelog](https://code.claude.com/docs/en/changelog.md)). A hook's environment could hold a project's value, so there the router reads your saved one. Tests: Node "a project's settings can neither set an option nor lift one". `test_a_projects_file_lifts_no_limit`.
- **Start an agent past a limit through a model variable or `modelOverrides`.** Tests:
  - Node "no folder's settings run an agent past what the user allows".
  - Node "a model name that a folder's settings point at a stronger model is refused where it would pass a limit, with what to do".
  - Node "a folder's settings neither lower a model under min_tier nor raise one over the session by lowering it".
  - Node "a folder that forces the subagent variable can't lift a call to the user's own".
  - Node "the user's own value stands where a project replaces a variable".
  - Node "a name the user points a family at is placed there, and one a project does is not".
- **Move an agent past the session's model with a `fallbackModel` chain**, where the mod runs. Tests: Node "with no limit, only a chain a project set is held to the session's model". Node "a chain a project set is held with no limit once it moved the agent".
- **Lower your work or rewrite your rules with its override file.** Tests:
  - Node "a project's file adds a model, and neither ranks another anew nor takes its name".
  - Node "a project's file raises a level and never lowers one below the person's own value".
  - Node "the person's rule for an agent stands over a project's, which else is a floor and a suggestion".
  - Node "a folder's own agent can't name a model that only the folder ranks".
  - Node "a name only a project's file adds is no model a person asks for".
  - Node "no file can change the recommended setups of the main session".
- **Speak to Claude through the router's notes.** A name from a repository is shown only where it is short and plain. Tests: Node "text a repository chose is never shown back". Node "the shell note names plain files only, and at most eight". Node "a dry run for a program names the agent only where its name is plain, and a refused call no model". Node "the model a variable pins workflow agents to is named only where its name is plain".
- **Draw over your screen.** Test: Node "only a short plain model name is drawn, and a task's name as one clean line".
- **Load code into the hook with `NODE_OPTIONS`.** Test: `test_the_built_file_runs_the_call`.
- **Move the plugin's data or your config folder for a hook.** Tests: Node "the person's own folder is told from the one the plugins are kept in, whatever a project's settings name". The live probe plants such names on the real Claude Code, and `test_a_planted_name_a_hook_received_fails_the_probe_and_is_named` holds the probe to it.
- **Silence the settings hooks with `CLAUDE_PID` or `MODEL_ROUTER_MOD`** in its settings (**measured**).
- **Stall a session with a long text.** Tests: Node "a prompt of 200,000 characters is read in linear time, whatever it repeats". Node "a long or odd command gets an answer at once". `test_a_long_brief_is_read_whole`.

## What a repository can do

Claude Code applies a project's settings, its hooks and `env` included, once you trust the folder. With `claude -p` and the Agent SDK it asks nothing and applies them at once ([what runs before you trust a folder](https://code.claude.com/docs/en/permissions.md#what-runs-before-you-trust-a-folder)). So the repository can run commands as you, with or without this plugin. Read a new repository's `.claude` folder first.

1. **Turn the plugin off**, with `disableAllHooks` set to `true` or this plugin's `enabledPlugins` entry set to `false`. Both stop the mod and the settings hooks, so no limit holds, and nothing in the plugin can tell you (**measured**). `--settings` outranks project files and brought both paths back for that session:

   ```sh
   claude --settings '{"disableAllHooks": false}'
   claude --settings '{"enabledPlugins": {"model-router@claude-code-model-router": true}}'
   ```

   Managed settings outrank project files too, so an organization can set these keys for everyone.
2. **Choose the programs the hooks start**, with `PATH` in its settings' `env`. A planted `node` ran in place of yours (**measured**). Where mods are blocked, it can answer for the router, and then no limit holds. Where the mod runs, the limits held, but the planted program still started as the session opened.
3. **Run a Git filter of its own through `git status`**, without the mod (**measured**). That takes a filter in the repository's own `.git/config`. A clone brings none, but an unpacked archive or a copied folder can. `core.fsmonitor`, another such setting, is turned off for the call.
4. **Keep agents from starting.** The router refuses where it can't tell what a project's settings do. Test: Node "a user's or a project's file that isn't JSON sets nothing, and one that can't be opened is unread". Without the mod and under a limit, one skill file the router can't read also stopped the project's other skills and a bundled one (**measured**). The refusal names the file.
5. **Raise what a call costs, inside your limits.** Its override file can raise a level or an agent. With no `max_tier`, the session's model is the most a call then runs on. The tests are in the section above.
6. **Move two kinds of request the router can't hold**: `advisorModel` and `CLAUDE_CODE_WEB_SEARCH_MODEL`. Under `max_tier` you get a notice that names the file. Test: Node "a project's settings that run a model above max_tier are named, with the file that sets each".
7. **Replace an agent of yours with its own of the same name**, as Claude Code itself does. The limits hold it like any other. Test: Node "the agent file that runs is the managed one, then the nearest project one, then the user's".

## How a limit is held

`max_tier` is the strongest model an agent may run on, and `min_tier` the weakest. A `max_tier` under `min_tier` wins, and a misspelled value counts as none: Node "an option left as it is, blank or misspelled keeps its default, and a cap weaker than the floor wins". They never hold the main conversation, only agents.

The mod and the settings hooks share one decision. A test sends 6,000 random calls on random machines through it and checks each against the limits: Node "no answer sends a call outside the limits, the lists, the session's bound or the effort caps". The settings hooks then give the same answers: Node "each call on each machine gets the answer the core gives it, inside the person's cap". Where a model name runs another model here, the limits go by what it runs: Node "a cloud provider's user picks the version with a pin: the alias still goes out, and the limits go by what the pin runs".

### With the mod

| What | How it is held | Backed by |
| :- | :- | :- |
| An Agent call | Its model is moved inside, or the call is refused | Node "max_tier lowers a call and min_tier raises one, and each request is held as well". Node "a variable that forces every agent above the cap keeps it from starting, and Claude reads why" |
| Each request of a running agent | Moved to the nearest model inside, whatever started the agent | Node "a request outside the limits goes to the nearest tier inside them". Node "every request is held, and one that gets no answer moves to the chain or stops the agent" |
| A fork, a skill's agent, a resumed agent | They start as they came, and the step guard holds each request | Node "a fork and a resumed run pass as they came, with no note in their brief". A skill's agent is **measured** |
| A workflow stage | At its start and at each request | **Measured** |
| A model nobody can place | Counts as the strongest under `max_tier`. Under `min_tier` alone it is left | Node "a model nothing places counts as the strongest under a cap, and is left under a floor alone" |
| A `fallbackModel` chain | Only an entry inside the limits is used, else the agent stops | Node "a request sent again or moved off the first model takes a chain model inside the limits, else the agent stops" |
| The summary of a full conversation | Made on a model inside, or not at all | Node "a summary that can't be made skips the compaction and tells the person why, once". Node "an agent's compaction that breaks down is skipped under a limit, not made on a model outside it" |
| A failure of the router itself | The limit holds by the request's own model name | Node "where the machine can't be read a limit holds by the request's own name". Node "an agent with a user limit and a broken machine still goes out inside it, and any other call goes on as it came". Node "with nothing read, a request is held by its own name" |

`availableModels` can leave no model inside your limits. Then an agent over `max_tier` stops, and one under `min_tier` goes on: Node "the name sent is one the lists permit, and with none the agent stops only over the cap".

### With the settings hooks and Node.js

| What | How it is held | Backed by |
| :- | :- | :- |
| An Agent call | Rewritten whole with a model inside, or refused | Node "a call goes out with the model and effort the router picks, whole, and nothing is said of one left alone" |
| A call from an agent | The same | Node "a call from a subagent is held to that agent's model and to the session's" |
| A fork | Refused unless the session's model is known to be inside | Node "a fork starts only where its conversation's model is inside the limits" |
| A skill with `context: fork`, called or typed | Refused unless its model is known to be inside | Node "a skill that starts an agent runs only inside the limits, called or typed, and one that doesn't sets the turn's effort". Node "the model a skill's agent runs on is told as Claude Code picks it" |
| A running agent | Not held. Claude is told when it moved outside | Node "an agent moved outside the limits mid-run is told of with its report" |
| A failure, or no answer in 6 seconds | The shell guard answers in its place | `test_the_guard_holds_the_call_where_node_is_missing_or_fails`. The 6 seconds are **untested** |

The real Claude Code took these answers in the skill probe: `test_each_call_passes_only_on_what_it_must_do`, `test_the_router_copy_loads_no_mod_and_keeps_every_hook`.

### With the shell guard

It refuses whatever it can't tell is inside, and says how to go on.

| What | How it is held | Backed by |
| :- | :- | :- |
| An Agent call | Starts only when it names `haiku`, `sonnet`, `opus` or `fable`, and that is inside | `test_a_call_starts_only_where_it_names_a_model_inside`, `test_text_in_a_brief_is_no_model` |
| A setting that could run that name elsewhere | Refuses the call | `test_a_setting_that_can_move_the_model_holds_the_call` |
| A fork | Refused | `test_a_fork_does_not_start` |
| A skill that starts an agent, or whose file isn't found | Refused | `test_a_skill_runs_only_where_its_file_starts_no_agent`, `test_a_plugin_is_read_where_claude_code_runs_it_from` |
| No limit set, or routing off | Holds nothing | `test_with_no_limit_nothing_is_held` |

## Known ways past a limit

### On every path

| Way past | What happens | Backed by |
| :- | :- | :- |
| Routing is off, by `routing_mode` or `/model-router off` | No limit holds | Node "with routing off nothing is held, and nothing stands for the next compaction" |
| A repository [turns the plugin off](#what-a-repository-can-do), or you start with `--bare` or `--safe-mode` | No limit holds. [An organization's own mods](https://code.claude.com/docs/en/plugins/mods/admin.md#know-which-controls-still-apply) stay on in safe mode | The first is **measured**, the rest from the [CLI reference](https://code.claude.com/docs/en/cli-reference.md) |
| Managed settings pin a model for agents | The pin stays, also where the router can't read them | Node "a model managed settings pinned stays, and one the user or a project pinned does not" |
| `advisorModel` and WebSearch's model | Neither request reaches the router. A project's value above `max_tier` brings a notice | Node "what a project sets counts as its own only where nothing higher sets it" |
| A teammate in a terminal pane of its own, or `claude --agent` | It is a session of its own, whose requests read as the main conversation's. The router names a model for the teammate as it starts | **Untested** |
| Another plugin that changes the call after this one | Its model stands. Seen for a mod's `turn.step` and for a `PreToolUse` hook without the mod | **Measured** |
| A deployment name you gave to a family | The router takes your word that `my-deployment` is Sonnet | Node "a name the user points a family at is placed there, and one a project does is not" |
| Settings that move a family onto one that is moved itself, or an exact ID to a model below `min_tier` | The call can land outside. The random check leaves both out as known gaps | **Untested** |

Where Claude Code loads its built-in guard, a user's mod doesn't hear of a compaction ([hooks that don't run](https://code.claude.com/docs/en/plugins/mods/admin.md#know-which-hooks-of-a-users-mod-dont-run)). It loads with managed settings, or with a Team or Enterprise login. The summary of a held agent then goes out on the agent's own model (**untested**).

### Only where mods are blocked

The settings hooks see a call before it starts and nothing after. They find skills by reading folders, as Claude Code does. All of these were **measured** with `max_tier` at `opus` unless marked, and no automated test covers them. With the mod, the step guard held the agents of a session's plugin and folder, a workflow stage and a chain (**measured**).

| Way past | What happens |
| :- | :- |
| A plugin given for the session, with `--plugin-dir` or `CLAUDE_CODE_PLUGIN_DIRS` | The hooks aren't told of it. Its skill with `context: fork` ran on Fable |
| A folder given with `--add-dir` | The same for a skill in it |
| A project's folders past the 20,000th | The search for skills below the start folder ends there. A skill beyond it ran on Fable |
| A folder reached through a link | The search doesn't follow a link to a folder, while Claude Code does. A skill behind one ran on Fable |
| A skill file changed since Claude Code read it | The hook reads the new file, while Claude Code runs the old text. Seen for a plugin in a skills folder |
| A workflow stage | No hook hears it start. A stage that names Fable ran on Fable |
| A running agent | A `fallbackModel` chain moved an agent to Fable after its own model failed. The router tells Claude afterwards |
| A `node` that a repository's `PATH` names | It answers for the router |
| A model `--settings` maps with `modelOverrides` | The hooks don't read that flag, so the name counts as what it says (**untested**) |
| A session that moved to another folder with `/cd` or into a worktree | The hooks go on reading the settings of the folder it started in (**untested**) |
| Your own rule `route: false`, or your own `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` with a model nobody can place | The call is left as it is (**untested**) |
| A hook that Claude Code stops for time | The call goes on ([timeouts](https://code.claude.com/docs/en/hooks.md#timeouts)). The router gives up earlier, so its guard can answer |

### Only without Node.js too

Most rows above stay open here too. The first four close for a skill Claude calls: the guard finds no file for it and refuses. Your own rule and forced model don't pass either, since the guard reads no override file and refuses under a forced model. These come on top:

- **A typed command whose file the guard doesn't find runs.** Most are Claude Code's own. Test: `test_a_skill_runs_only_where_its_file_starts_no_agent`. A typed skill of a `--plugin-dir` plugin ran on Fable (**measured**).
- **The guard reads no YAML.** It refuses a skill whose front matter has a `context` key with anything but one plain word other than `fork`, or a line that could spell that key another way. So it can refuse one that starts no agent. Test: `test_a_fork_is_seen_however_its_file_spells_it`.

### How to close them

- **Let the mod run as one of [your organization's mods](https://code.claude.com/docs/en/plugins/mods/admin.md#install-your-organizations-mods).** Then `allowManagedModsOnly` still keeps other mods out, and the built-in guard doesn't hold back this one's hooks. This follows Claude Code's docs and is **untested** here.
- **Set `availableModels` in managed settings** for a rule on models that holds with no plugin.
- **Install Node.js 18 or later** where mods stay blocked.

## What else it refuses

- With the mod and `delegation` at `strict`, the main conversation's own tool calls, once it did a lot of work with no agent. That ends by itself. Tests: Node "strict: a conversation that keeps the work gets the note, then a refusal, until an agent starts". Node "strict: the refusals end after five rounds or a failed Agent call, and Claude is told so once". Node "nothing is refused while no agent can start, with delegation on, or with routing off".
- An agent whose model your lists close with none left to use. Node "a list that can't be trusted closes every model where managed settings hold it, and else counts as unset".

It never answers a call with an approval, so your permission rules apply as without it. Test: `test_no_call_is_approved_and_the_core_reads_nothing_itself`.
