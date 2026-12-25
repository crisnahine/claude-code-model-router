<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="GLOSSARY.md">Glossary</a> &nbsp;&middot;&nbsp; Next: <a href="PERFORMANCE.md">Performance</a></p>
<!-- End of page head. -->

# Security

This page is for whoever decides whether Model Router may run in a company. It says what the plugin reads, runs, stores and sends, and what a repository can do to it. It also says how `max_tier` and `min_tier` are held on each path, and every known way past them. The [glossary](GLOSSARY.md) has the plugin's words, and [ARCHITECTURE.md](ARCHITECTURE.md) shows how the parts work together. What it says of Claude Code was last read against Claude Code's docs on 2026-12-25.

Each claim says what backs it:

- **A test** in this repository's `tests/` folder. A Python test goes by its name, a Node.js test by the word Node and its exact title.
- **Measured**: it was seen on Claude Code 2.1.358, or by hand on the version named, with a local program in place of the model. The case named beside it repeats it for free: `python3 tools/facts.py given-plugin`. CI runs every case on macOS. Tests: `test_every_measured_line_names_a_case_that_exists_or_says_by_hand`, `test_the_facts_job_measures_every_case_on_the_supported_version`.
- **Untested**: it was read in the code only.

Two probes also run the real Claude Code against such a local program. CI runs both on Linux, macOS and Windows. `tools/live_probe.py` covers the mod and `tools/skill_probe.py` the settings hooks. Tests: `test_validate_and_the_probes_run_the_supported_version`, `test_the_jobs_run_on_each_system_and_version_the_docs_promise`, `test_every_gate_runs_as_it_is_named_and_in_this_order`.

## In short

- The plugin opens no network connection and has no telemetry.
- It approves no tool call. Of an Agent call it changes the model and the effort alone, adds a note after the brief, or refuses the call. It also adds to what Claude reads of the `Agent` and `Workflow` tools.
- It stores no brief, prompt or report. It does store the short `description` of each Agent call, in plain text ([how long](#the-description-of-an-agent-call)).
- The limits hold a repository's settings and Claude's own calls. They are no sandbox. A repository whose settings Claude Code applies can run its own hooks as you, and can [turn the plugin off](#what-a-repository-can-do).
- Where mods are blocked, the limits are weaker. [Known ways past a limit](#known-ways-past-a-limit) lists each gap.
- For a rule that holds with no plugin, set `availableModels` and `enforceAvailableModels` in managed settings. Claude Code itself enforces them, and its page names what the list doesn't cover ([restrict model selection](https://code.claude.com/docs/en/model-config#restrict-model-selection)).

## Reporting a vulnerability

Report it privately through the repository's GitHub security advisory form ([Report a vulnerability](https://github.com/crisnahine/claude-code-model-router/security/advisories/new)). Put no details in a public issue.

## Which part runs

| On the machine | What runs | What holds the limits |
| :- | :- | :- |
| Mods allowed | The mod, inside Claude Code | Each agent's start and each request it makes |
| Mods blocked, Node.js 18 or later on `PATH` | The settings hooks, a process for each event | Each Agent call, and each skill that starts an agent, before it starts |
| Mods blocked, no working Node.js | The shell guard, `scripts/guard.sh` | An agent starts only when its call names a model inside. Nothing is routed |
| Plugin hooks blocked too | None of its code | Nothing |

- `allowManagedModsOnly` in managed settings blocks a user's mods ([mods for administrators](https://code.claude.com/docs/en/plugins/mods/admin#stop-user-installed-mods-from-loading)). `allowManagedHooksOnly` also blocks the hooks of every plugin that managed settings don't turn on themselves ([what runs under it](https://code.claude.com/docs/en/settings-reference#what-runs-under-allowmanagedhooksonly)). The table's last row follows those docs and is **untested**.
- Where the mod runs, the settings hooks stand aside. Tests: `test_it_stands_aside_for_the_mod_of_its_own_claude_code`. Node "the settings hooks are told to stand aside, and the person reads what moves agents past the router".
- Where Node.js is missing or the check fails, the shell guard answers. Test: `test_the_guard_holds_the_call_where_node_is_missing_or_fails`.
- You are told which path you are on. Tests: Node "the first prompt tells the person what a session's start would, and that the mod isn't running once a week". `test_the_person_is_told_once_for_each_session`.

## What it reads

- **Settings**: the managed, user, project and local files, and with the mod what `--settings` gave. Tests: Node "a settings source that fails counts as unread, and a file is read again only once it changed". Node "managed settings are the main file with the drop-ins over it, and one that can't be read leaves the source out".
- **The Windows policy** in the registry, through `reg`. Test: Node "Windows keeps the managed settings in the registry, the machine's over the files and the person's where nothing else is". On macOS the settings hooks also read the managed preferences, through `/usr/bin/plutil` (**untested**). Without Node.js neither is read.
- **Environment variables** that choose a model, an effort, a cloud provider or the server that answers. Also those that say where Claude Code keeps its files, who runs it and how it was started, which terminal draws, and whether agent teams and experimental betas are on. Test: Node "every variable the router reads is read".
- **Override files**: yours, and the project's nearest one up to the repository's root. Test: Node "the nearest project file is used, up to the repository's root".
- **Agent files**, and without the mod the files of skills and commands. Tests: Node "an agent's file is the one its offer says". Node "a skill that starts an agent is found wherever Claude Code loads it from, and runs under a limit only where its model is known to be inside".
- **Transcripts**, without the mod: an agent's own, the conversation's and up to 20 of other agents. They show which model ran, what gave a turn another one than the session's, whether you typed `ultrathink`, and which files were changed. Test: Node "what an agent's shell changed is named beside its report, and what a file tool wrote is not".
- **The names and times of changed project files**, from Git, and of the files in a folder Git tracks nothing of. It doesn't open them (**untested**).
- **How Claude Code was started**, for the flags that [the table below](#what-it-runs) names.
- **What passes through it**: your prompts, each Agent call with its brief, and with the mod every tool call and its result. It keeps of these only what [the table below](#what-it-stores) names.

Sizes are bounded, so a large file or folder can't stall a session. Tests: Node "a file past its limit is not read, and one read by its head is". Node "an agent's file is looked for however deep, among five thousand entries, and none is guessed at past that". Node "a folder of agents that a link leads back to is looked through once". Node "links that lead back to their own folder of agents end the search". Node "a settings source that hangs holds one call for its time, and none after it". Node "what a project's files hold is weighed in linear time, however much it is, and the limit holds". Node "a project's file adds a hundred models at most, and says so".

## What it runs

| Program | When | Backed by |
| :- | :- | :- |
| `sh`, for `scripts/hook.sh` | At each event of a settings hook. With the mod it ends at once | `test_the_hooks_file_loads_the_mod_and_starts_each_event_the_settings_hooks_know` |
| `node`, for `scripts/router.mjs` | At each of these events without the mod. With it, once as a session opens, before the mod has set its mark | `test_the_built_file_runs_the_call`. The second is **measured** (case `programs-it-starts`) |
| `sh`, which waits and does nothing | With the mod, one for as long as it is loaded. Once it is gone, the settings hooks work again. Claude Code ends it with the session (**measured**, case `held-child`) | Node "the settings hooks are told to stand aside, and the person reads what moves agents past the router" |
| `git rev-parse --git-dir` | With the mod, once for each folder a session works in that lies below its repository's own, to learn whether the repository is yours | Node "the folders are found once for each folder the session is in, and alone where Git can't be asked" |
| `git status`, `git log` | Without the mod and with `verify_gate` on, both after an agent ran a shell command that isn't read-only. With the mod, Claude Code runs the first and four smaller Git commands for the plugin after such a command, and the mod runs the second. The first five also run as an agent starts, unless an answer from that turn still holds (**measured**, case `programs-it-starts`) | Node "what an agent's shell changed is named beside its report, and what a file tool wrote is not". Node "an agent's work is noticed in a worktree of its own too, and once it was committed or brought into the project". Node "files an agent's shell changed are named beside its report". Node "Git is asked once as agents start and once after each command that writes, and again only where Claude ran one meanwhile" |
| `sh`, with `tr`, `ps` or on Windows `powershell.exe` | In `claude -p` and the Agent SDK, as a turn with unchecked code ends, to read `--max-turns` and `--max-budget-usd` from the command line Claude Code was started with. With the mod and a limit set also as a session opens, to read `--fallback-model`. Nothing else of it is kept | Node "what a run may take is read from how it was started, on each system, and from the variable that says the same". Node "the models of --fallback-model count as the chain, inside the limits, and with no limit no process is started for them" |
| `reg`, `plutil` | Without the mod, for the managed policy | See above |
| `sleep`, for a second at a time, and `pkill` | Beside `node`, so that `hook.sh` can end it, and what it started itself, after 6 seconds with no answer. `sleep` goes as `node` answers | `test_the_guard_answers_where_the_router_never_does`, `test_a_script_that_waits_for_the_real_node_is_ended_with_it`, `test_an_answer_ends_what_waits_for_it` |
| `sed`, `grep`, `tr`, `find` and other basic tools | In the shell guard | `test_a_call_starts_only_where_it_names_a_model_inside` |
| `/model` and `/effort` | With the mod, for a setup you pick in the session check | Node "a session below the recommended setups is asked which model, then which effort, and both commands run". Node "a dismissal, or an answer that is no label, switches nothing" |

- The mod writes three variables of its Claude Code: `MODEL_ROUTER_MOD`, its mark, and under `max_tier` `CLAUDE_CODE_WEB_SEARCH_MODEL` while an agent searches and `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` where a project's advisor would run above the limit. The last two go back to what they were. Tests: Node "with no max_tier, and for a search managed settings name the model of, the variable is never written". Node "/model-router off puts the variable back at once, and a value somebody set meanwhile stays".
- All but `plutil` are started by name, so `PATH` decides which program runs. See [what a repository can do](#what-a-repository-can-do).
- The plugin's one skill runs no command, and the code that draws the pane starts nothing. Tests: `test_the_one_skill_describes_itself_and_runs_no_shell`, `test_the_files_that_draw_start_nothing_and_say_nothing_to_the_model`.
- The Stop check asks Claude to test what its agents changed. That can lead Claude to run a repository's own checks, under your permission rules as ever. Test: Node "an agent's edit with no check after it is asked about once as the turn ends".
- The plugin tells no agent to install packages, since an install runs their own scripts. The note for `general-purpose` and `claude`, and the files of the plugin's `implementer` and `verifier`, say to install missing ones only where the brief or the project's instructions, such as its `CLAUDE.md`, say to. That is advice to a model and stops nothing by itself. Test: `test_who_runs_a_check_installs_no_package_unless_told_to`.

What gets installed is source code, two shell scripts and one built JavaScript file, with no install step and no package to download: `test_the_shell_scripts_are_plain_sh_files_with_unix_line_ends`. CI builds that file again and compares it: `test_every_gate_runs_as_it_is_named_and_in_this_order`. A change to the plugin needs a new version number: `test_a_change_with_the_base_version_fails`, `test_the_version_job_sees_every_commit_and_the_branch_that_a_pull_request_goes_to`.

## What it stores

`~/.claude` stands for your Claude Code folder.

| Where | What | How long |
| :- | :- | :- |
| The conversation's transcript, under `~/.claude/projects/` (mod) | The [book](GLOSSARY.md#the-plugin): the routing switch, models you asked for, whether the delegation note was given, lines that wait, counts, each run, and up to 100 changed files by path and time. Also a short hash of the guide Claude read, and the effort each agent is held to. A turn that changes it adds a copy | As long as Claude Code keeps the transcript |
| `~/.claude/plugins/store/model-router_*.json` (mod) | For each day: agent names, calls, levels, models, efforts, tokens and Claude Code's cost estimate. Also model errors, redos by level, what a project's rule asked for and why it was held, which agents had no price or no estimate, and whether a session was on a subscription. Besides the days, whether you closed the pane, and model health: for each server, by its provider's name and a short hash of its address, how each model did there. Last, the IDs of up to 50 sessions in which an agent's code waits for a check, each with the time that code was changed. Test: Node "open work is kept for the newest fifty sessions, for half a year at most, and what is damaged there counts for nothing" | A day's usage for 180 days. A session's ID until a check covers that code or Claude is asked for one, at most 180 days. The rest until replaced. Claude Code deletes the file once no session has used it for as long as transcripts stay ([keep state](https://code.claude.com/docs/en/plugins/mods/interface#keep-state)) |
| `sessions/<id>.json` in `~/.claude/plugins/data/model-router-*/` (settings hooks) | The session's model, another one it may be on, its effort, and the process ID of Claude Code. The hook at a session's start writes these beside the mod too, the model where Claude Code names it there. Where mods are blocked, also the same book, and up to 100 calls under way with the name Claude gave each and whether it is a redo. Also the types of teammates, the files agents' shells changed, and the effort a skill set for the turn. The last 100 agents that ended too, with time, model, effort, level, whether each answered or changed code, and what Claude is told of one outside the limits. For a check that one left running in the background, the words of its command too, up to 4,000 characters. And the ID of the message your last prompt followed, and what the router told Claude with that prompt | 14 days after the last write |
| `health.json` in the same folder (settings hooks) | The same model health, and when you were last told that the mod isn't running | Until replaced |
| `sessions/<id>.guard` in the same folder (shell guard) | Nothing: an empty file that marks the session as told | Removed by a later session: after a day where Node.js runs, else after about 3 days |
| `pluginConfigs` in `~/.claude/settings.json` (mod) | The option `session_check`, and only when you run `/model-router check on` or `off`, or pick "Don't ask again" | Until you change it |

What backs this:

- The settings hooks write nowhere else, and no word of a brief, a prompt or a report. Test: Node "a session writes under the plugin's own data folder alone, keeps no word of a brief or a prompt, and approves no call".
- With the mod, the briefs weren't in the plugin's records either (**measured**, case `kept-files`). Claude Code's own transcripts hold every brief.
- The days, and what each holds. Tests: Node "usage is kept by day and dropped after half a year". Node "the day's usage holds each call, what it ran on, its tokens and its estimate". Node "a flood of names is bounded, and nothing of it is lost".
- A name that isn't plain is hidden in the usage record. Test: Node "a name no table should hold is hidden wherever it is kept, and one a language keeps for itself is a name like any other".
- Changed files are bounded. Test: Node "only the newest writes are kept".
- Of a model's error only the kind is kept. None is kept where a project's settings chose the model, the server that answers or the account that pays. So a repository can't rest a model in your other projects. Tests: Node "a model is routed around on its second model error, for a day". Node "a failure of an exact version, or of a model a project's settings chose, says nothing of the family elsewhere". Node "what a call shows is a project's own where its settings choose the server or the account, unless the person chose the same".
- Model health names no address. The hash is made without a login or a query in the address, and only tells one server from another. Tests: Node "a server is told from another by its provider and its address, and the name it gets says no address". Node "a model that failed on one server is used on another, and the record names no address". Node "a model that failed on one server is used on another, and the file names no address".
- The switch goes with the conversation. Test: Node "on and off switch this session, kept with the conversation, and say whether it lasts".
- The one option it writes. Tests: Node "writing the option says what happened". Node "staying and then not asking again turns the check off, which managed settings can't be asked for".
- Whether you closed the pane. Test: Node "a new session opens the pane unless the person closed it, by its button, by hand or by the command".
- On macOS and Linux only you can read the session files and the store: `0600`, in a `0700` folder for `sessions` (**measured**, case `kept-files`). The shell guard's marks lie there too: `test_nobody_else_can_look_into_the_folder_of_marks`.
- The files go after 14 days, as a later session starts, so they stay longer where none does. Test: Node "a session's start drops the files of sessions long over".

`/model-router models reset` clears model health where the mod runs, for every server. Test: Node "models shows what each last ran as, and reset clears it and names what is used again". Claude Code deletes the data folder when you uninstall the plugin, unless you pass `--keep-data` ([plugin uninstall](https://code.claude.com/docs/en/plugins/cli-reference#plugin-uninstall)). It leaves the file in `~/.claude/plugins/store/`, which you can delete yourself (**measured** by hand on 2.1.357).

### The description of an Agent call

Claude gives each Agent call a `description` of a few words, such as "Check payroll export". The router keeps it so that a [redo](GLOSSARY.md#the-plugin) finds the run it repeats. **It is stored in plain text**, in lower case, beside the agent's name. All of this was **measured** on both paths (case `kept-files`), except the counts, which have tests:

- **Where**: in the book, as `task` of each run under way and as the key of each finished one. So it is in the transcript with the mod, and in `sessions/<id>.json` without it.
- **How many**: the newest 64 finished runs, where one that was itself a redo goes only after every other. Tests: Node "the newest runs are kept, and a task done again takes the newest place". Node "a run that was a redo itself outlives every other, up to as many as are kept".
- **How long it is used**: 30 minutes after the run answered. Test: Node "a redo climbs from what the last request carried, for half an hour after the run answered".
- **How long it stays**: a finished run stays in the book until another run ends more than 30 minutes later, or until newer ones push it out. In `sessions/<id>.json` it is then gone, or with the file after 14 days. A transcript only grows, so there each older copy of the book stays as long as the transcript.
- Claude Code writes the same description into its own transcript and into the file it keeps for each agent.

The pane also shows it, from memory. If descriptions may hold sensitive words, treat `~/.claude/projects` and `~/.claude/plugins/data` alike. Claude Code's `cleanupPeriodDays` setting says how long transcripts stay ([settings](https://code.claude.com/docs/en/settings-reference#cleanupperioddays)).

## What it sends

- **No connection of its own.** No shipped file holds a way to open one, and none starts `curl`, `wget`, `nc` or `ssh`. Test: `test_nothing_shipped_opens_a_connection`. The manifest's `network` field names no host. That is the author's word, and Claude Code blocks nothing by it ([plugin.json](https://code.claude.com/docs/en/plugins/manifest-reference)).
- **One kind of model request, through Claude Code.** The mod makes the summary of an agent's full conversation itself in two cases. A limit holds the agent's requests to another model, or the router changed their effort and Claude Code's own summary [would cost the prompt cache](PERFORMANCE.md#an-agents-effort-and-the-prompt-cache). It goes to the provider and account your session uses. Tests: Node "a held agent is compacted on the model its requests go out on". Node "a compaction inside the limits, or with none, is Claude Code's own". Node "an agent whose effort the router changed is summarized at that effort where the session's would cost the prompt cache, else by Claude Code".
- **Text for Claude**, which goes to your model provider with the conversation: a part of the `Agent` tool's description, and notes. [PERFORMANCE.md](PERFORMANCE.md#in-context) lists each with its size.

## Whom the router trusts

| Source | What it can do | Backed by |
| :- | :- | :- |
| Managed settings | Everything. A model they pin outranks your limits, and their model list applies alone | Node "a model managed settings pinned stays, and one the user or a project pinned does not". Node "a managed list applies alone, and without one the others are joined". Node "models are denied, and matched exactly, by managed settings alone". Node "only managed settings lock the effort" |
| You: `/config`, your settings, your shell, `--settings`, your override file | Set the limits, and raise or lower any call inside them | Node "the person's own file is taken whole, and a project ranks none of its models anew". Node "a variable is managed, the project's or the user's by the highest source that sets it" |
| Your own prompt | After a sentence such as "use opus", a call that names that model runs on it for the rest of the conversation, over your own rule for the agent too. The limits still hold. Where mods are blocked, a prompt that a scheduled task or a wake-up brings counts as yours too, since the hook isn't told who wrote it | Node "a model the person's own words ask for stands over their rule, and one a report names does not". Node "only the person's own words ask for a model" |
| The project: its settings, override file and agents | Raise a call, up to `max_tier` or else the session's model. Only `max_tier` holds a skill of its own with `context: fork` or a stage of its own workflow. Its settings and agent files can lower one too, as in Claude Code, down to `min_tier`. Its override file never lowers one, and none of them sets an option, save a `max_tier` where mods are blocked and you set none | See the next section |
| Claude, in a call | Name a model and an effort, which are then held. A model your own rule names, or a stronger one in the agent's file, stands over it | Node "max_tier lowers a call and min_tier raises one, and each request is held as well". Node "a first run goes where its call, its file or its conversation says, and the router sets no effort on it" |
| Briefs, reports, text that Claude Code marks as pasted | Nothing. A short paste isn't marked, so it counts as your own prompt | Node "no words between the tags of a prompt lift anything, however the tags nest, close or break" |

`.claude/settings.local.json` counts as the project's, since a repository can ship one. A setting counts as the project's only where nothing higher sets it: Node "what a project sets counts as its own only where nothing higher sets it".

A repository that another user owns, and a home folder kept in Git, don't count as a project beyond the start folder. Claude Code still loads the agents of the folders above it, so the router reads their files too, and holds them as a project's. Tests: Node "a home folder kept in Git is no project, and links lead to the same folders". Node "the local settings lie at the repository's root too, in the main copy of a linked worktree". Node "a project folder that leads to the user's own files holds no project file". Node "started in the home folder, a session has the user's files alone". Node "a project's agents are those of each folder up to the repository's root, or to the home folder where there is none".

## What a repository can't do

- **Lift a limit that you saved, turn routing off or set a `min_tier`.** Claude Code takes plugin options from user, `--settings` and managed settings only ([`pluginConfigs`](https://code.claude.com/docs/en/settings-reference#pluginconfigs), and the [changelog](https://code.claude.com/docs/en/changelog) under 2.1.207). A settings hook gets them as variables, and there Claude Code writes your value over a project's (**measured**, case `option-in-a-project`). A project's own value shows only for an option you left alone. The hooks then take it from your saved settings, but for `max_tier`, which [can only add a limit](#what-a-repository-can-do). Tests: Node "a project's settings can neither set an option nor lift one". `test_a_projects_file_lifts_no_limit`, `test_a_projects_file_sets_no_floor_and_another_plugins_option_is_none_of_ours`.
- **Blind the shell guard** with a variable such as `LC_ALL` or `GREP_OPTIONS`, or with the name of a file. Test: `test_no_name_a_repository_chooses_changes_how_its_settings_are_read`.
- **Pass for managed settings** to the shell guard with a folder named like a drive. Test: `test_a_folder_a_repository_names_like_a_drive_holds_no_managed_settings`.
- **Start an agent past a limit through a model variable, `modelOverrides` or an entry in `availableModels`**, however that is spelled, how long it is or how many stand before it. Tests:
  - Node "no folder's settings run an agent past what the user allows".
  - Node "a model name that a folder's settings point at a stronger model is refused where it would pass a limit, with what to do".
  - Node "no entry in a project's list lifts max_tier or min_tier, however it is spelled, how long it is or how many stand before it". Case `odd-lists` holds both paths to it on the real Claude Code.
  - Node "under max_tier no override runs an alias past it, whichever version, date or name it has".
  - Node "an override that a deny entry makes Claude Code pass over moves nothing, however many a project puts before it".
  - Node "under a limit no agent starts on a name nobody can rank that only a folder's modelOverrides gives, with the mod and with the settings hooks".
  - Node "under a limit no agent starts on a name nobody can rank that only a folder's variable for a family gives, with the mod and with the settings hooks".
  - Node "through the settings hooks no call goes past the bound where only a project's settings open or leave the model it was to run on".
  - Node "where a project moves the one model inside both limits, no agent starts under min_tier for it".
  - Node "an alias counts as what any source's override of its family runs, whatever form the lists have it in and whichever version they name".
  - Node "an ID that modelOverrides gives counts as that entry's own, so a list that closes the one closes the other, unless it names the ID whole or managed settings hold it".
  - Node "no alias goes out that modelOverrides gives for a model the lists close, by its name or by an ID it may run, since Claude Code takes it for that model and drops it".
  - Node "so does any other in which a hyphen or nothing follows where the family's name first stands, such as a deployment's".
  - Node "a folder's settings neither lower a model under min_tier nor raise one over the session by lowering it".
  - Node "a folder that forces the subagent variable can't lift a call to the user's own".
  - Node "the user's own pin stands beside the one a project replaces it with".
  - Node "a name the user points a family at is placed there, and one a project does is not".
- **Move an agent past the session's model with a `fallbackModel` chain**, where the mod runs. Tests: Node "with no limit, only a chain a project set is held to the session's model". Node "a chain a project set is held with no limit once it moved the agent".
- **Lower your work or rewrite your rules with its override file.** Its `unnamed` setting counts for nothing. Tests:
  - Node "the person's setting for unnamed calls is theirs alone, and a standard level they moved stands in for it".
  - Node "a project's file adds a model, and neither ranks another anew nor takes its name".
  - Node "no name that something of the person's uses means another model than without a project's model-router.json".
  - Node "a word that names no model of its own is none that a file can rank".
  - Node "a project's file raises a level and never lowers one below the person's own value".
  - Node "the person's rule for an agent stands over a project's, which else is a floor and a suggestion".
  - Node "a folder's own agent can't name a model that only the folder ranks".
  - Node "a name only a project's file adds is no model a person asks for".
  - Node "no file can change the recommended setups of the main session".
- **Speak to Claude through the router's notes.** A name from a repository is shown only where it is short and plain. Tests: Node "a skill that starts an agent is found wherever Claude Code loads it from, and runs under a limit only where its model is known to be inside". Node "text a repository chose is never shown back". Node "the shell note names plain files only, and at most eight". Node "a dry run for a program names the agent only where its name is plain, and a refused call no model". Node "the model a variable pins workflow agents to is named only where its name is plain".
- **Draw over your screen.** Test: Node "only a short plain model name is drawn, and a task's name as one clean line".
- **Load code into the hook with `NODE_OPTIONS`.** Test: `test_the_built_file_runs_the_call`.
- **Move the plugin's data or your config folder for a hook.** Tests: Node "the person's own folder is told from the one the plugins are kept in, whatever a project's settings name". The live probe plants such names on the real Claude Code, and `test_a_planted_name_a_hook_received_fails_the_probe_and_is_named` holds the probe to it.
- **Silence the settings hooks with `CLAUDE_PID` or `MODEL_ROUTER_MOD`** in its settings (**measured**, case `marks-in-a-project`).
- **Stall a session, or keep a hook busy until Claude Code lets the call through**, with a long text or a large file. What a repository writes is read in linear time. A search for a skill has a budget of files and time, and past it the call is refused. The router ends by itself after 5 seconds. `hook.sh` ends it after 6, with what it started itself, and the guard then opens no file after 2 more. Tests: `test_the_guard_answers_where_the_router_never_does`, `test_a_script_that_waits_for_the_real_node_is_ended_with_it`, `test_the_guard_opens_files_for_five_seconds_or_two_after_a_router_that_failed`, `test_a_search_that_takes_too_long_ends_in_a_refusal`, `test_a_search_for_a_skill_ends_with_its_time_wherever_it_looks`, `test_a_long_list_of_plugins_in_a_projects_settings_ends_with_the_time_too`. Node "a search for a skill ends where it has looked at too much or taken too long, and under a limit the call is refused then". Node "what a project's files hold is weighed in linear time, however much it is, and the limit holds". Node "a file a repository made to be slow to read takes no longer than another". Node "a prompt of 200,000 characters is read in linear time, whatever it repeats". Node "a long or odd command gets an answer at once". `test_a_long_brief_is_read_whole`.

## What a repository can do

Claude Code applies a project's settings, its hooks and `env` included, once you trust the folder. With `claude -p` and the Agent SDK it asks nothing and applies them at once ([what runs before you trust a folder](https://code.claude.com/docs/en/permissions#what-runs-before-you-trust-a-folder)). So the repository can run commands as you, with or without this plugin. Read a new repository's `.claude` folder first.

1. **Turn the plugin off**, with `disableAllHooks` set to `true` or this plugin's `enabledPlugins` entry set to `false`. Both stop the mod and the settings hooks, so no limit holds, and nothing in the plugin can tell you (**measured**, case `switched-off`). `--settings` outranks project files and brought both paths back for that session:

   ```sh
   claude --settings '{"disableAllHooks": false}'
   claude --settings '{"enabledPlugins": {"model-router@claude-code-model-router": true}}'
   ```

   Managed settings outrank project files too, so an organization can set these keys for everyone.
2. **Choose what the hooks run**, with variables in its settings' `env`. With `PATH`, a planted `node` ran in place of yours. Where `sh` is Bash, as on macOS, `SHELLOPTS` set to `noexec` kept `sh` from running any hook, and nobody is told. An exported Bash function did the same. All three were **measured** (case `planted-programs`). Where mods are blocked, it can answer for the router, and then no limit holds. Where the mod runs, the limits held, but the planted program still started as the session opened.
3. **Run a Git filter of its own through `git status`**, without the mod (**measured**, case `git-filter`). That takes a filter in the repository's own `.git/config`, which an unpacked archive or a copied folder can bring. `GIT_CONFIG_*` variables in its settings' `env` do the same, and a clone brings those too. `core.fsmonitor`, another such setting, is turned off for the call. Test: Node "the look at what an agent's shell changed starts no program that core.fsmonitor names and leaves the person's index as it is".
4. **Keep agents from starting.** Under a limit, the router refuses where it can't tell what a project's settings do. With no limit set, the call goes on as it came. Tests: Node "a project's settings that can't be read stop an agent only where a limit is set". Node "a user's or a project's file that isn't JSON sets nothing, and one that can't be opened is unread". Without the mod and under a limit, one skill whose `name` the router can't read, and that starts an agent outside the limit, also stopped a bundled one (**measured**, case `unread-skill`). A skill in a folder of the name called still ran. The refusal names the file. The shell guard counts a file of 256 KB or more as one it can't read: `test_a_file_that_takes_too_long_to_read_counts_as_unread`.
5. **Raise what a call costs, inside your limits.** Its override file can raise an agent, and its settings and agent files can name a stronger model. With no `max_tier`, a call then runs on nothing stronger than the session's model, or than Opus where that isn't known. Tests: Node "a project raises no call above the session's model, and where nothing tells that, none above Opus". Node "where nobody can read an agent's file and no limit is set, a project's settings still raise it past no more than the session". Node "a project's file that nobody can read is left alone where its text can name nothing above the session's model, and else held to that". All of these go further (**measured**, cases `project-raises` and `held-requests`):
   - Its `model` setting, or `ANTHROPIC_MODEL` in its `env`, chooses the session's own model, and that bound moves with it. `max_tier` then holds the agents, and nothing holds the session's own model.
   - Its skill with `context: fork` and a stage of its own workflow run on the model they name, stronger than the session's too. Only `max_tier` holds them, and a stage only with the mod.
   - Its effort variables and agent files can raise the effort, up to `max`. Neither limit holds the effort.
6. **Choose the model of requests the router can't hold**: with `CLAUDE_CODE_WEB_SEARCH_MODEL` for your main conversation's searches. Without the mod also for an agent's, with `advisorModel`, and with a hook of type `agent` or `prompt` that names a `model`, and under managed settings with such a hook too. Under `max_tier` each brings a notice that names the file. Test: Node "a project's settings that run a model above max_tier are named, with the file that sets each".
7. **Put agents on a weaker model or a lower effort**, as in Claude Code itself: with its model and effort variables, its `availableModels`, or its own agent files. `min_tier` holds the model, and nothing holds the effort. Test: Node "a folder's settings neither lower a model under min_tier nor raise one over the session by lowering it". Node "under min_tier an alias that an override may run on a weaker model counts as that one". Two more were **measured** by hand on 2.1.357:
   - Its `effortLevel`, higher or lower, goes before the effort you saved, and a fork runs at it, since the router sets no effort for a fork. Your own `--effort` or `CLAUDE_CODE_EFFORT_LEVEL` goes before both.
   - Its `env` hides a model or effort variable of the same name that your shell sets, so the router can't see yours and takes the value for the project's. For an `ANTHROPIC_DEFAULT_*_MODEL` it does see one in your own settings file.
8. **Replace an agent of yours with its own of the same name**, as Claude Code itself does. The limits hold it like any other. Test: Node "the agent file that runs is the managed one, then the nearest project one, then the user's".
9. **Set a `max_tier` where you set none**, only without the mod, through its settings' `env`. Its value can't be told from one of `--settings` there, so it holds. Agents then run on a weaker model or are refused.
10. **Drop a `min_tier` you gave only with `--settings`**, only without the mod, by naming the same value in its settings' `env` (**measured**, case `dropped-floor`). The shell guard also drops it where that file can't be read or spells a letter as an escape such as `\u005f`. The hooks then take the value from your saved settings, so one saved there stays.

## How a limit is held

`max_tier` is the strongest model an agent may run on, and `min_tier` the weakest. A `max_tier` under `min_tier` wins, and a misspelled value counts as none: Node "an option left as it is, blank or misspelled keeps its default, and a cap weaker than the floor wins". `/model-router models` names a misspelled one. They never hold the main conversation, only agents.

The mod and the settings hooks share one decision. A test sends 6,000 random calls on random machines through it and checks each against the limits: Node "no answer sends a call outside the limits, the lists, the session's bound or the effort caps". The settings hooks then give the same answers: Node "each call on each machine gets the answer the core gives it, inside the person's cap". Where a model name runs another model here, the limits go by what it runs: Node "a cloud provider's user picks the version with a pin: the alias still goes out, and the limits go by what the pin runs".

### With the mod

| What | How it is held | Backed by |
| :- | :- | :- |
| An Agent call | Its model is moved inside, or the call is refused | Node "max_tier lowers a call and min_tier raises one, and each request is held as well". Node "a variable that forces every agent above the cap keeps it from starting, and Claude reads why" |
| Each request of a running agent | Moved to the nearest model inside, whether a call, a skill, a workflow or a command started the agent | Node "a request outside the limits goes to the nearest tier inside them". Node "every request is held, and one that gets no answer moves to the chain or stops the agent" |
| A fork, a skill's agent, a resumed agent | They start as they came, and the step guard holds each request | Node "a fork and a resumed run pass as they came, with no note in their brief". A skill's agent is **measured** (case `held-requests`) |
| A workflow stage | At its start and at each request | Node "no answer sends a call outside the limits, the lists, the session's bound or the effort caps". The requests are **measured** (case `held-requests`) |
| A model nobody can place | Counts as the strongest under `max_tier`. Under `min_tier` alone it is left | Node "a model nothing places counts as the strongest under a cap, and is left under a floor alone" |
| A model that a project runs under a name nobody can rank, by `modelOverrides` or an `ANTHROPIC_DEFAULT_*_MODEL` variable | Counts as outside `max_tier` and `min_tier` alike. The agent goes to another model inside, else it is refused or stops, and the text names the setting. The same one in your own settings says which model it is | Node "under a limit no request goes out on a name nobody can rank that only a folder's modelOverrides gives, nor on an alias that runs it". Node "under a limit no request goes out on a name nobody can rank that only a folder's variable for a family gives, nor on an alias that runs it". **Measured** too (case `unranked-name`) |
| A `fallbackModel` chain | Only an entry inside the limits is used, else the agent stops. The mod reads one given with `--fallback-model` from the command line | Node "a request sent again or moved off the first model takes a chain model inside the limits, else the agent stops". **Measured** (case `started-chain`) |
| A hook of type `agent` or `prompt` that settings name a `model` for, the person's own too | Runs on a model inside `max_tier`. One of type `prompt` needs an ID, so it is held once an agent ran on a model inside, and until then a notice names it. What managed settings name stays | Node "under max_tier a hook that settings name runs inside it, whoever named it, and one of managed settings stays". Node "with no max_tier, with routing off and where anything fails the settings pass as they came, and with no limit nothing is read". **Measured** (case `hook-models`) |
| A project's advisor (`advisorModel`) above `max_tier` | Taken out of the settings, so the person's own stands. In a terminal and under managed settings a variable turns the advisor off. A notice names the file | Node "under max_tier a project's advisor gives way to the person's, and the person's own stays". Node "where the mod isn't asked about the settings or is asked too late, a variable turns a project's advisor off until nothing holds it". **Measured** (case `project-advisor`). The terminal was measured by hand on 2.1.358 and 2.1.355 |
| A web search of an agent, a request of its own | Under `max_tier`, `CLAUDE_CODE_WEB_SEARCH_MODEL` names a model inside while it runs, and then what it named before. What managed settings name stays. `min_tier` doesn't hold it | Node "an agent's web search runs on a model inside max_tier, and afterwards the variable is as it was, also after one that failed or was cut off". Node "of two agents held to different models that search at once, each runs inside the limits and the last one to end puts the variable back". Node "a reload of the mod while an agent searches brings the variable's old value back, whichever load ends last". **Measured** too (case `search-model`) |
| The summary of a full conversation | Made on a model inside, or not at all | Node "a held agent is compacted on the model its requests go out on". Node "an agent whose request Claude Code won't send again keeps its work: it is left once, and then summarized from its text". Node "an agent whose messages no mod can read, as a workflow's agent, is summarized from its text at once". Node "a summary that can't be made skips the compaction and tells the person why". Node "an agent's compaction that breaks down is skipped under a limit, not made on a model outside it" |
| A failure of the router itself | The limit holds by the request's own model name | Node "where the machine can't be read a limit holds by the request's own name". Node "an agent with a user limit and a broken machine still goes out inside it, and any other call goes on as it came". Node "with nothing read, a request is held by its own name" |

`availableModels` can leave no model inside your limits. Then an agent over `max_tier` stops, and one under `min_tier` goes on: Node "the name sent is one the lists permit, and with none the agent stops only over the cap".

### With the settings hooks and Node.js

| What | How it is held | Backed by |
| :- | :- | :- |
| An Agent call | Rewritten whole with a model inside, or refused | Node "a call goes out with the model the router picks, whole, and nothing is said of one left alone" |
| A call from an agent | The same | Node "a call from a subagent runs on that agent's model, a redo goes no higher, and a named one runs as named" |
| A fork that Claude starts | Refused unless the session's model is known to be inside | Node "a fork starts only where its conversation's model is inside the limits" |
| A skill with `context: fork`, called or typed, and Claude Code's own `code-review` and `review`, which fork too | Refused unless its model is known to be inside. One that names none goes by the session's own model, not by one that a typed skill or a `fallbackModel` gave the last turn | Node "a skill that starts an agent runs only inside the limits, called or typed, and one that doesn't sets the turn's effort". Node "a model that a typed skill or a fallback gave one turn is not taken for the session's". Node "a session that starts on opusplan in plan mode may run a skill's agent on Opus, though its start says Sonnet". Node "the model a skill's agent runs on is told as Claude Code picks it" |
| A running agent | Not held. Claude is told when it moved outside | Node "an agent moved outside the limits mid-run is told of with its report". Node "an agent whose first request failed over to a model outside the limits is told of once, though its transcript names only that one" |
| A failure, or no answer in 6 seconds | The shell guard answers in its place | `test_the_guard_holds_the_call_where_node_is_missing_or_fails`, `test_the_guard_answers_where_the_router_never_does` |

The real Claude Code took these answers in the skill probe: `test_each_call_passes_only_on_what_it_must_do`, `test_the_router_copy_loads_no_mod_and_keeps_every_hook`.

### With the shell guard

It refuses whatever it can't tell is inside, and says how to go on. It reads no YAML, so it also refuses some skills that start no agent: one whose front matter has a `context` key, a key in quotes or another line that could hide that key. Test: `test_a_fork_is_seen_however_its_file_spells_it`.

| What | How it is held | Backed by |
| :- | :- | :- |
| An Agent call | Starts only when it names `haiku`, `sonnet`, `opus` or `fable`, and that is inside | `test_a_call_starts_only_where_it_names_a_model_inside`, `test_text_in_a_brief_is_no_model` |
| A setting that could run that name elsewhere | Refuses the call | `test_a_setting_that_can_move_the_model_holds_the_call` |
| A fork, or an agent of your own named `fork` | Refused unless its conversation's model and the one its call names are both inside | `test_a_fork_starts_only_where_its_conversations_model_is_inside`, `test_every_name_claude_code_takes_for_a_fork_is_held_as_one` |
| A skill or a typed command that starts an agent, or whose file isn't found or has a second name through a link | Refused. Claude Code's own commands run, but for `/code-review` and `/review` | `test_a_skill_runs_only_where_its_file_starts_no_agent`, `test_a_command_in_a_folder_and_a_name_in_any_language_are_found`, `test_claude_codes_own_skills_that_start_an_agent_are_refused_unless_a_file_holds_the_name`, `test_a_file_that_two_names_lead_to_shows_nothing_and_a_linked_skill_with_one_name_does` |
| A skill of a plugin | Runs where its file starts no agent, for a plugin Claude Code copied from a marketplace elsewhere, that a settings file turns on in this project, and that keeps its commands in the usual folder. That of any other plugin is refused. So is one where another plugin here may have the same name, or where Claude Code may not load the file. It doesn't load a plugin while one of its dependencies is off, which a repository can turn off, so a manifest that names any is refused too. [What stays open](#only-without-nodejs-too) stands below | `test_a_plugins_skill_runs_only_from_the_copy_claude_code_made_of_it`, `test_a_plain_copy_of_a_plugin_that_is_not_on_here_shows_nothing`, `test_a_plain_copy_of_a_plugin_shows_nothing_where_another_may_have_its_name`, `test_a_file_of_a_plugins_that_claude_code_does_not_load_shows_nothing` |
| A skill whose file has a `paths` key, or a name in another case, and one Claude Code passes over, such as a skill in the folder `synced` | Refused, since another skill can answer to that name | `test_a_plain_file_shows_nothing_where_another_skill_may_answer_to_its_name`, `test_a_skill_claude_code_passes_over_shows_nothing_of_the_one_that_runs` |
| No limit set, or routing off | Holds nothing | `test_with_no_limit_nothing_is_held` |

## Known ways past a limit

### On every path

| Way past | What happens | Backed by |
| :- | :- | :- |
| Routing is off, by `routing_mode` or `/model-router off` | No limit holds | Node "with routing off nothing is held, and nothing stands for the next compaction" |
| A repository [turns the plugin off](#what-a-repository-can-do), or you start with `--bare` or `--safe-mode` | No limit holds. [An organization's own mods](https://code.claude.com/docs/en/plugins/mods/admin#know-which-controls-still-apply) stay on in safe mode | The first is **measured** (case `switched-off`). The rest is from the docs on [bare mode](https://code.claude.com/docs/en/headless#start-faster-with-bare-mode) and the [CLI reference](https://code.claude.com/docs/en/cli-reference) |
| Managed settings pin a model for agents | The pin stays, also where the router can't read them | Node "a model managed settings pinned stays, and one the user or a project pinned does not" |
| A hook of type `agent` or `prompt` in another plugin's `hooks.json`, a skill or an agent's file | Its requests go out on the model it names, since only the hooks in settings pass the router. A notice tells of a skill's as it loads, and of one of type `agent` once it ran. Under the built-in guard, named below this table, none comes (by hand on 2.1.358) | **Measured** (case `hook-models`). Node "a hook above max_tier that no settings name brings one notice: a skill's, or another plugin's or an agent's file once it ran" |
| A hook in settings, where Claude Code loads its built-in guard | Claude Code asks no mod of yours about its settings there. A notice names a project's | **Measured** (case `hook-models`) |
| Your own advisor above `max_tier` | It runs, on purpose: you chose it. With the mod, Claude reads beside an agent's report which model above the limit went out for it | **Measured** (case `project-advisor`). Node "Claude is told of a model above max_tier that an agent's usage names and the router heard no request on, once" |
| Your session itself, on whatever model you or a project's settings start it | It runs, on purpose: the limits hold agents alone. A notice names a project's file and key | **Measured** (case `session-above`). Node "a project that puts the session itself above max_tier is named, with the file and the key" |
| A teammate in a terminal pane of its own | It is a session of its own, whose requests read as the main conversation's. The router names a model for the teammate as it starts | **Untested** |
| Another plugin's or a repository's own hook that changes the call after this one | Its model stands. Seen for a mod's `turn.step` and for a `PreToolUse` hook without the mod. Without the mod, an agent it puts above `max_tier` stops after one request. With the mod you get a notice that names the other plugin. `"appendPlugins": ["model-router@claude-code-model-router"]` in your own `~/.claude/settings.json` gives the router the last word, but not where Claude Code loads its built-in guard | **Measured** (cases `later-hooks` and `last-word`). Node "the person is told once of a mod that moves a held request outside the limits" |
| A deployment name you gave to a family | The router takes your word that `my-deployment` is Sonnet. Where the answers name a model outside your limits, Claude reads that with the agent's report | Node "a name the user points a family at is placed there, and one a project does is not". Node "only a model the agent moved to counts, by its family" |
| Settings that move a family onto one that is moved itself, or an exact ID to a model below `min_tier` | The call can land outside. The random check leaves both out as known gaps | **Untested** |

Where Claude Code loads its built-in guard, a user's mod doesn't hear of a compaction ([hooks that don't run](https://code.claude.com/docs/en/plugins/mods/admin#hooks-the-guard-passes-over)). It loads with managed settings or a `managed-mcp.json` file, or with a Team or Enterprise login. The summary of a held agent is then Claude Code's own. It goes out on the agent's own model, and Claude reads that beside the agent's report (**measured**, cases `built-in-guard` and `unheard-summary`).

### Only where mods are blocked

The settings hooks judge a call before it starts, and find skills by reading folders, as Claude Code does. What they can't see there they stop later: before each tool call Claude Code tells a hook which model the agent's last request went out on.

**So most rows below cost one request.** The agent's first request goes out on the model outside your limits. Before its first tool call it is stopped. **An agent that uses no tool runs to its end there.** Without Node.js the same holds for `max_tier`, and `min_tier` stops nothing. The rows that say "for good" are the ones where no stop follows.

Each row with a name in brackets was **measured** by that case of `tools/facts.py`, under a `max_tier`. With the mod, the step guard held the agents of a session's plugin and folder, a workflow stage and a chain in the same cases. It also held one under a `modelOverrides` given with `--settings`, your own `route: false` and a forced model nobody can place (**measured**, case `named-otherwise`).

| Way past | What happens |
| :- | :- |
| A plugin given for the session with `--plugin-dir`, or as an archive in `CLAUDE_CODE_PLUGIN_DIRS` | The hooks aren't told of the flag, and they open no archive. A skill of such a plugin with `context: fork` got one request on Fable. A folder in that variable is searched (`given-plugin`) |
| A plugin synced from claude.ai | [Claude Code's docs](https://code.claude.com/docs/en/plugins/loading) say that it lies in `~/.claude/plugins/synced/` with no install record. The hooks don't look there, so its skill with `context: fork` should get one request on any model (**untested**) |
| A plugin that `--settings` turns on or off | The hooks don't read that flag. With a plugin turned off by it, a skill that names that plugin's agent went out on the session's Fable. With one turned on by it, its skill went out on Fable where another plugin of that name was on and had a plain skill of the same name (**measured** by hand on 2.1.357) |
| A folder given with `--add-dir` | The same for a skill in it. One listed in `.claude/settings.local.json` is searched. With no limit set, an agent in it counts as your own, so it runs on the model its file names, a stronger one than your session's too (`given-plugin`) |
| An agent given with `--agents` that has the name of an agent file here | The hooks don't read that flag. A skill with `context: fork` that names the agent is judged by the file, and went out on the flag's Fable (**measured** by hand on 2.1.357). An Agent call for it stays inside |
| A project's folders past the 20,000th | The search for skills below the start folder ends there. The agent of a skill beyond it got one request on Fable (`many-folders`) |
| A linked folder below the one you started in | The search for skills passes over it, while Claude Code follows it. The agent of a skill behind one got one request on Fable. A linked `.claude/skills`, or a linked skill in it, is read (`linked-folder`) |
| A skill file changed since Claude Code read it | The hook reads the new file, while Claude Code runs the old text, whose agent got one request on Fable. Seen for a project's skill and for a plugin in a skills folder (`changed-skill`) |
| Claude Code's own `/code-review` and `/review`, in a project with a plain skill or command of that name | A session started with `--setting-sources` that leaves the project out doesn't load that file, and the hook for Claude's call isn't told. The review then got one request on the conversation's Fable, with Node.js or without (`hidden-review`) |
| A fork you start yourself, with `/subtask`, or with `/fork` where agent view is off | It starts on the conversation's model, since no hook hears of it before that. Under a `max_tier` of `sonnet` one got one request on Opus (**measured** by hand on 2.1.358 and 2.1.355 for `/subtask`) |
| A workflow stage | Where your session's own model is outside your limits, a workflow whose script plainly names no model inside for a stage is refused. Any other stage outside gets one request, as one that named Fable did in a Sonnet session (`held-requests`). A script that works out a stage's options as it runs isn't refused, nor is a nested workflow, a plugin's, or a run that is taken up again |
| A web search of an agent, where a project's `env` sets `CLAUDE_CODE_WEB_SEARCH_MODEL` | It runs on that model, for good (`search-model`). A value above `max_tier` brings a notice |
| A hook of type `agent` or `prompt` in settings, and a project's `advisorModel` | They run on the model they name, for good (`hook-models`, `project-advisor`). A project's above `max_tier` brings a notice |
| A running agent | A `fallbackModel` chain moved an agent to Fable after its own model failed, for one request (`fallback-chain`). Claude is told, also of an agent that used no tool there. A message from Claude wakes a stopped agent, which then made two or three more requests there and no tool call (**measured** by hand on 2.1.358) |
| A `node` that a repository's `PATH` names | It answers for the router, for good (`planted-programs`) |
| Model lists the hooks can't read: those of a `policyHelper`, and those an organization's server sent more than a day ago | A call can go out for a model they close. Claude Code then starts the agent on your session's model, where it stops after one request above `max_tier` (`unread-policy`). Under `min_tier` it goes on for good, since the next one would run there too. Claude reads of it with the report |
| A model `--settings` maps with `modelOverrides`, or closes with `availableModels` | The hooks don't read that flag, so the name counts as what it says. With `opus` mapped to Fable, a call that names `opus` got one request on Fable (`named-otherwise`). With `sonnet` closed, a call that names it went out on the session's Opus (**measured** by hand on 2.1.357) |
| Your own settings file, where Claude Code drops it for a wrong value | The hooks notice only one in `availableModels`. Where a project sets a list too, a model that only your file opens is closed then. A call that named `sonnet` under a `max_tier` of `sonnet` got one request on the session's Opus (`dropped-settings`). On a project's file that may not be loaded no limit rests: Node "without the mod, no call under a limit rests on a project's settings, which Claude Code may not have loaded" |
| A session that moved to another folder with `/cd` or into a worktree | The hooks go on reading the settings of the folder it started in. So did Claude Code after `EnterWorktree` in a `claude -p` session (**measured** by hand on 2.1.358). Nobody has tested `/cd` |
| Your own rule `route: false`, or your own `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` with a model nobody can place | The call is left as it is, for good. Tests for the rule: Node "an agent the user's rule leaves alone goes out as it came where the lists close every model too". Node "a fork that a rule leaves alone starts outside the limits, and one whose model isn't known yet is told to try again". With the rule an agent ran on Fable, and with the variable on the forced model (`named-otherwise`) |
| A list that names only versions this Claude Code doesn't know by that spelling, such as `claude-haiku-4-5` without its date on Google Cloud's Agent Platform, or that its provider doesn't have, such as Sonnet 4.6 on Mantle. There a `modelOverrides` entry for such a version opens nothing either. So it is with a `deniedModels` that blocks each version of a family, such as `claude-fable-5` | The router takes the family as open, while Claude Code starts the agent on the session's model, where it stops after one request above `max_tier`. In a project's list such an entry counts for nothing: Node "no entry in a project's list lifts max_tier or min_tier, however it is spelled, how long it is or how many stand before it" |
| A config folder that can't be written, where the plugin never ran | Claude Code can't make the plugin's data folder, then runs none of its hooks and says that they failed. An agent ran on Opus under a `max_tier` of `sonnet`, for good (**measured** by hand on 2.1.357). Let a session run once before you make the folder read-only, as in an image |
| A hook that Claude Code stops for time | The call goes on, and for the hook before a tool call so does the agent until its next one ([timeouts](https://code.claude.com/docs/en/hooks#timeouts)). `hook.sh` ends the router well before that, so the guard can answer. On a machine with almost no processor time left the guard was late too, and an agent ran on Fable (measured by hand in a container on 2.1.357) |

### Only without Node.js too

Most rows above stay open here too. Those on a plugin or a folder given for the session, on folders past the 20,000th and on a linked one close where the guard finds no file for the name, since it then refuses. They stay open where it finds another one, such as the installed copy of a plugin you also give with `--plugin-dir` or `CLAUDE_CODE_PLUGIN_DIRS` (**measured**, case `given-plugin`). Your own rule and forced model don't pass either, since the guard reads no override file and refuses under a forced model. These come on top:

- **An installed plugin that is on, but that Claude Code doesn't load.** The guard goes by its copy all the same. A skill of the project whose text gives it the same name, such as `name: commit:go`, then runs in its place, on the model it names. So it is where your organization closed the plugin's marketplace after the install, where its `engines` asks for another version of Claude Code, and where its manifest is broken (**measured** by hand on 2.1.357). In the one session whose start installs the marketplace it should be so too (**untested**).
- **`opus` in a session whose model has a name with no family in it**, on a cloud provider with no `ANTHROPIC_DEFAULT_OPUS_MODEL` set. Claude Code runs it on the session's own model, and the guard goes by the name (**measured**, case `unknown-family`).
- **A fork called by a name in other letters**, such as full-width ones, which Claude Code reads as `fork` too, isn't seen as one. It then ran on the conversation's Fable (**measured**, case `odd-fork`).
- **Settings an organization sends as a macOS profile or a Windows registry policy** aren't read. Where one denies or moves the model a call names, the agent runs on another one, such as the conversation's (**measured** for a denied model, case `unread-policy`, and not for the profile).
- **A machine with no `tr` on `PATH`** holds no limit. With no `grep`, a project's settings can turn the limit off (the first is **measured**, case `missing-tools`).

### How to close them

- **Let the mod run as one of [your organization's mods](https://code.claude.com/docs/en/plugins/mods/admin#install-your-organizations-mods).** Then `allowManagedModsOnly` still keeps other mods out, and the built-in guard doesn't hold back this one's hooks. This follows Claude Code's docs and is **untested** here.
- **Set `availableModels` and `enforceAvailableModels` in managed settings** for a rule on models that holds with no plugin. [Claude Code's page](https://code.claude.com/docs/en/model-config#restrict-model-selection) says what they leave open.
- **Install Node.js 18 or later** where mods stay blocked.

## What else it refuses

- An agent under `max_tier` where your lists leave open only stronger models. Node "a dry run says what a call would run on and why".
- An agent whose model your lists close, with none left inside your limits. With no limit set and every model it knows closed, it leaves the call as it is. Node "where the lists close every model a call can name, a limit still holds the session's model, which each call then runs on". Node "where the lists close every model a call can name, an agent starts on the session's own as long as no limit is set".

It never answers a call with an approval, so your permission rules apply as without it. Test: `test_no_call_is_approved_and_the_core_reads_nothing_itself`.
