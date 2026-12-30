<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Next: <a href="FAQ.md">Questions</a></p>
<!-- End of page head. -->

# Guide

How to install Model Router, what you see, and what you can set. The [README](../README.md) says what it is and who needs it.

- New here: [install it](#install-update-and-uninstall), then read [your first session](#your-first-session).
- Have your own requests run on a cheaper model where that suits them: [Session routing](#session-routing).
- Change something: [Configuration](#configuration) lists the settings by task.
- Something looks wrong: [Fix a surprise](#fix-a-surprise).
- An organization or a cloud provider sets the rules: [Third-party providers](#third-party-providers), [Organization allowlists](#organization-allowlists) and [Where mods are blocked](#where-mods-are-blocked).
- The rules in full: from [Who decides the model](#who-decides-the-model) on. The [glossary](GLOSSARY.md) explains the words.

## Install, update and uninstall

You need:

- Claude Code 2.1.355 or later. In a terminal, `claude --version` shows yours and `claude update` updates it. On the `stable` channel, or with Homebrew, WinGet, apt, dnf or apk, [it takes another step](FAQ.md#what-happens-on-an-older-claude-code). The desktop app has a copy of its own: type `/status` in the Code tab and read the Claude Code row, and update the app if it is older. The VS Code panel has its own copy too, with the version number of the extension: update the extension if it is older.
- `sh` on your `PATH`. macOS and Linux have it. On Windows it comes with Git for Windows, whose recommended setup leaves it off the `PATH`. Run `where.exe sh`, and if that prints no path, add `C:\Program Files\Git\bin` to your `PATH`. Without `sh` none of the plugin's [settings hooks](GLOSSARY.md#the-plugin) starts, and [where mods are blocked](#where-mods-are-blocked) nothing holds your limits.
- Node.js 18 or later on your `PATH`, only where your organization [blocks mods](#where-mods-are-blocked), which are plugin code that runs inside Claude Code.

This version was checked on 2.1.358, the newest Claude Code in the terminal, VS Code and the desktop app when the checks began.

To install it for all your projects, run this in Claude Code, in a terminal or in VS Code:

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

In a terminal, if you paste it, press `y` to add the marketplace, then Enter on **Install for you**. If you type it out, it installs at once and asks nothing first. VS Code asks whether you trust the marketplace, then for whom to install: choose **Install for you**.

In the desktop app, click **+** next to the prompt box and open the [plugin browser](https://code.claude.com/docs/en/plugins/install#install-a-plugin). Add the marketplace `crisnahine/claude-code-model-router` there, then add Model Router from it.

To see that it works, type `/model-router`: it answers that routing is on.

The rest runs in your shell:

| To | Run |
| :- | :- |
| Install it for one project | `claude plugin install model-router --marketplace crisnahine/claude-code-model-router --scope project`, or `--scope local` for you alone |
| Install it without our benchmark on your disk | `claude plugin marketplace add crisnahine/claude-code-model-router --sparse .claude-plugin plugins`, then `claude plugin install model-router@claude-code-model-router`. The marketplace's folder then takes some 13 MB in place of 62, measured by hand on 2.1.358. The download is as large either way. It needs Git 2.35 or later, and updates keep it that way. If you have the plugin already, remove it and its marketplace first, as below |
| Update it | `claude plugin update model-router@claude-code-model-router` |
| Turn it off, or on again | `claude plugin disable model-router@claude-code-model-router`, or `enable`. Where it is installed for a project, that changes the project's settings, so for everybody in it. With `--scope local` it counts for you alone |
| Remove it | `claude plugin uninstall model-router@claude-code-model-router`, with `--scope project` or `local` for such an install. It deletes your options too, such as `max_tier`. `--keep-data` keeps only the data folder. A project where you turned it on by itself, with `enable --scope local` or after a `disable --scope local`, keeps an entry of its own, and Claude Code would bring the plugin back there without your options. Then run `claude plugin marketplace remove claude-code-model-router`, which takes the plugin and its marketplace out everywhere. The usage history in `~/.claude/plugins/store/` stays for a time: to remove it at once, delete its file |

After one of these, run `/reload-plugins` in a session that is already open. To get updates on their own, turn on auto-update for the marketplace in the **Marketplaces** tab of `/plugin`.

In a shell, the install ends by saying that some options are not yet set. You can leave them: each has a default.

With `--scope project`, commit `.claude/settings.json`. Each teammate then runs the same command once in their clone, and sets their own limits.

## Your first session

You can work as you did before. The status line and [the pane](#the-routing-pane) open with the session. In a narrow terminal a button above the prompt opens the pane.

**Your first prompt is sorted**, where you never changed Claude Code's default and it is Opus 5.6 at `medium` effort ([not on every account](#session-routing)). Sonnet reads it first. An ordinary one then runs on Sonnet, and a line in the chat says so. ([Session routing](#session-routing))

The rest starts with Claude's first agent:

1. **Claude picks the agent's model**, by the guide below.
2. **A line under the agent call** says which model it runs on and why. ([In a session](#in-a-session))
3. **A check before a turn ends.** When an agent changed code and no check has run on it since, Claude is asked once to run one. ([The check before a turn ends](#the-check-before-a-turn-ends))

The guide is a short text that the plugin adds under the list of agents that Claude reads, so Claude has it in view each time it starts one. It says:

| Work | Model |
| :- | :- |
| Finding one thing, reading out what plainly stands in a few files or pages, or running checks and reporting | Haiku |
| Finding or listing every one of something | Sonnet |
| Applying written rules to records or settings, sorting by given criteria, answering what given files settle, or checking a worked-out answer, figure or quote against the files it came from | Sonnet |
| Writing, moving or fixing something to a brief that settles the approach (for a fix, the cause too), where tests or a comparison would show a fault | Sonnet |
| Everything else: designs, reviews, open research, a cause nobody has found (even behind a failing test), a test suite that must catch faults nobody has seen yet, and work on security or concurrency. Judgment that no written rule or brief settles belongs here too, such as a build whose approach is open. Each part of a review counts as one, a search for defects too, and so does the question whether a finding is real | Your session's own model. In a Fable session it is Opus, save for work that one agent carries for hours by itself |

If you, your `CLAUDE.md`, a skill or the agent's file names a model, the guide tells Claude to use that one. The guide only moves work to cheaper models. If Claude would have named a cheaper model anyway, that choice stands, with two exceptions: the work in the last row, and Haiku for a list that must be complete.

This list is for agents. The option [`session_routing`](#session-routing) also sorts your own prompts. It gives Sonnet more of them, such as plain reviews, since you read the answer and can ask again.

To see what is going on, run `/model-router`. [Commands](#commands) lists what else it can tell you.

## Configuration

Find your task here. Options are set in `/config`: type the option's name, such as `max_tier`, in the search there. The row shows a title in words. In VS Code, open `/plugins` and choose **Configure options** in the plugin's row: a gear icon, or an entry under **⋯**. In the desktop app, open **Plugins** in its settings, choose **Model Router** and then **Settings**. What you save in the desktop app counts in new sessions.

| You want to | Do this |
| :- | :- |
| Keep agents off costly models | Set `max_tier`, for example to `sonnet` |
| Keep agents off Haiku | Set `min_tier` to `sonnet` |
| Have agents run at your session's own effort, also over `high` | `{"agent_effort": "session"}` in your [override file](#override-files) ([more](#effort)) |
| Use a certain model for one piece of work | Say so in your prompt: "Use opus for the review." ([More](#asking-for-a-model)) |
| Leave the built-in Explore on the model Claude Code gives it: your session's own, or from Fable mostly Opus | `{"agents": {"Explore": {"route": false}}}` in your [override file](#override-files) |
| Have ordinary requests of your own run on Sonnet | Nothing to set if you never changed Claude Code's default and it is Opus 5.6 at `medium` effort ([not on every account](#session-routing)): `session_routing` is at `auto`. If you saved a model or an effort above `medium`, or your default is another one, set it to `always` ([more](#session-routing)) |
| Have Sonnet choose the effort of each prompt, all on Opus | Set `session_routing` to `off`, and leave `prompt_effort` at `on` ([what it saves and costs](#effort-for-each-prompt)) |
| Keep every prompt at your session's effort | Set `prompt_effort` to `off` |
| Set limits in a session whose model has a gateway's or a cloud provider's own name | `{"session_family": "opus"}` in your override file, with the family that the model is of ([more](#third-party-providers)) |
| Skip the check at the end of a turn | Set `verify_gate` to `false` |
| Fix one agent's model | In your override file: `{"agents": {"my-agent": {"model": "opus"}}}` |
| Leave one agent alone | `{"agents": {"my-agent": {"route": false}}}` in your override file |
| Run a subagent on Sonnet when its call names no model | `{"unnamed": {"needs": 2, "effort": "medium"}}` in your override file |
| Do the same for workflow stages and teammates too | Set `CLAUDE_CODE_SUBAGENT_MODEL` to `sonnet`, under `env` in `~/.claude/settings.json`. Claude then gets no guide |
| Turn routing off for one conversation | Run `/model-router off`. `/model-router on` turns it back on, and so does `/clear` |
| Turn the plugin off in one project | In your shell, in that project's folder: `claude plugin disable model-router@claude-code-model-router --scope local` |
| Turn routing off everywhere | Set `routing_mode` to `off` |
| Choose which version `haiku` or `sonnet` runs | See [Third-party providers](#third-party-providers) |

### Options

| Option | Values, the default first | What it does |
| :- | :- | :- |
| `session_routing` | `auto`, `always`, `off` | Which model [your own conversation](#session-routing) runs on. `always` chooses it by the work your prompts ask for. `auto` does so only in an Opus 5.6 session at `medium` effort or below for which nothing names a model, and not in `claude -p`. `off` never changes it |
| `max_tier` | `none`, `haiku`, `sonnet`, `opus`, `fable` | The strongest model an agent may run on. A stronger one is lowered to it. Your own conversation may still run on a stronger one, but only on the model you chose for your session. With the mod it also holds [hooks that ask a model](#what-max_tier-holds-beside-agents) |
| `min_tier` | `none`, `sonnet`, `opus`, `fable` | The weakest model an agent may run on. A weaker one is raised to it, unless [no model from there up can run](#organization-allowlists). Session routing goes to none below it either, so with `opus` no prompt goes to Sonnet. If `max_tier` is weaker, `max_tier` wins, and a line at the start says so |
| `verify_gate` | `true`, `false` | [The check before a turn ends](#the-check-before-a-turn-ends), and the notes about unchecked work |
| `routing_mode` | `auto`, `off` | `off` leaves every call as it is. Your limits, the guide, the notes, the checks, [session routing](#session-routing) and `prompt_effort` stop too |
| `look` | `cast`, `night`, `board`, `tide`, `ladder` | [What the pane draws](#the-looks) over its list of agents |
| `prompt_effort` | `on`, `off` | With `on`, in an Opus session [Sonnet chooses the effort of each prompt](#effort-for-each-prompt): `medium`, `high` or `xhigh`, whatever the session's level. In `claude -p` none gets more than the session has. On another model it only lowers ordinary ones. `off` leaves every prompt at your session's effort |

To set options in a file, put them in `~/.claude/settings.json` under the plugin's name:

```json
{"pluginConfigs": {"model-router@claude-code-model-router": {"options": {"max_tier": "opus"}}}}
```

Write a value as the table has it. In a terminal, an open session takes a change by itself within seconds, and a limit then holds the agents at work too (measured by hand on 2.1.358). With `session_routing`, a conversation that had an answer stays on your session's model until `/clear` or a compaction. Claude Code puts the default in place of any other, so `Sonnet` with a capital sets no limit. `/model-router models` names such an option. A misspelled `session_routing` or `prompt_effort` counts as `off`, since its default is on. Two mistakes cost more than the one option:

- `verify_gate` takes only `true` or `false`, without quotes. With `"false"`, `0` or a list of texts, Claude Code doesn't load the mod, and the [settings hooks](#where-mods-are-blocked) take over.
- With `null`, a map, or a list that holds anything but text as the value of any option, of any plugin, Claude Code drops that whole settings file. A `max_tier` in it then holds nothing.

A project's settings can't set these options. The exception: [where mods are blocked](#where-mods-are-blocked), a project's `max_tier` counts if you set none.

### Override files

Your override file is `~/.claude/model-router.json`, or `model-router.json` in `$CLAUDE_CONFIG_DIR` when you set that. It applies everywhere, and a change is read on its own.

```json
{
  "agents": {
    "code-reviewer": {"model": "opus"},
    "model-router:scout": {"level": "standard"},
    "my-agent": {"route": false}
  },
  "levels": {"complex": {"effort": "xhigh"}},
  "unnamed": {"needs": 2, "effort": "high"},
  "agent_effort": "medium"
}
```

| Key | What it does |
| :- | :- |
| `agents.<name>.model` | The model for that agent, also when Claude names another. With no limit set, a name on the call that the router can't place, such as `gpt-5`, stays. A full ID, such as `claude-opus-5-5`, keeps that version. [Where mods are blocked](#where-mods-are-blocked) the hooks can write only a family's name, so there its usual version runs, also for a full ID in a project's agent file. With `max_tier` or `min_tier` set, so it is for a full ID in an agent file of your own or in your `CLAUDE_CODE_SUBAGENT_MODEL`. Your limits, your own words in a prompt, a [redo](#redo), `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` and, for a workflow stage, `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` come before it. It doesn't reach the agent of a skill with [`context: fork`](#workflows-teams-and-forks). Use the name a call uses, such as `model-router:scout` |
| `agents.<name>.level` | The lowest [level](#the-ladder) the agent runs at. A call below it gets that level's model and effort, and one that `max_tier` or your lists lower gets the effort. Where the router can't find the agent's file and the call names no model, it counts only if it asks for more than your session has |
| `agents.<name>.route` | `false` leaves the agent's call alone. It doesn't count for an agent whose file is a project's, since a project could give its own agent that name: set a `model` or a `level` for that one. With the mod, `max_tier` and `min_tier` still hold its requests. With the settings hooks and Node.js they don't. Without Node.js this key isn't read, and your limits hold |
| `levels.<level>.needs` | How strong a model the level needs: 1 is Haiku, 2 Sonnet, 3 Opus, 4 Fable. A level never needs less than the one below it, so raising one lifts those above it too. Set for `lookup`, it also moves the built-in Explore. Set for `standard`, it also stands in for `unnamed` when you have none |
| `levels.<level>.effort` | The level's effort: `low`, `medium`, `high`, `xhigh` or `max`. `null` leaves it to Claude Code |
| `models.<name>` | Adds or re-ranks a model, with a `strength` from 0 up and a `cost`, which are ranks and not prices. A level and `unnamed` take the model with the lowest `cost` of those strong enough. The name must be one the Agent tool accepts |
| `unnamed` | Both `needs` and `effort`, for a call that names neither a model nor an effort, in a session on a stronger model. With one of them missing, or a `needs` that only the strongest model meets, the setting is left out. Without it, such a call runs on your session's model. It leaves out workflow stages, teammates, and the built-in agents that [`CLAUDE_CODE_SUBAGENT_MODEL`](#who-decides-the-model) leaves out. It also leaves out agents whose file names a model or an effort, says `inherit` or can't be found. Where its model is closed, resting or outside your limits, the setting does nothing |
| `agent_effort` | The most [effort](#effort) an agent takes over from your session when nobody chose one for it: `high`, `medium`, or `session` for all of it. Without the key it is `high` |
| `session_family` | The family of your session's model: `haiku`, `sonnet`, `opus` or `fable`. Set it where that model's name is a gateway's or a cloud provider's, and doesn't say it. Your limits then hold an agent on that model too. The router doesn't read `behavesAs` in a row of [`modelPicker`](https://code.claude.com/docs/en/settings-reference#modelpicker), so set this key beside it. `none` is as without the key |

A key that starts with `$`, such as `$comment`, is for your own notes. `schema` is the number of the file's format, `1` now, and you can leave it out.

`agent_effort` and `session_family` also count as options in your `settings.json`, for whoever saved them there. The file goes before that. They don't show in `/config`.

With `unnamed` set, the guide tells Claude to name your session's model for the work that [stays on it](#your-first-session), since leaving the model out no longer means that one.

A project can have a `.claude/model-router.json` too, with the same keys except `unnamed`, `agent_effort` and `session_family`. The nearest one from your start folder up to the repository's root counts. One over 64 KiB is not read.

This file of a project can only raise an agent:

- It raises an agent no higher than your session's model, or than `max_tier` when you set one. With no `max_tier`, a skill that you type or a `fallbackModel` can run one turn on a stronger model, which is then the most. Where Model Router can't tell your session's model, as with some gateways, Opus is the most.
- Its `level` counts by the model alone: an agent that already runs on that model or a stronger one keeps its effort.
- Its rule for a model counts only when the call names none. Its `model` and `level` for an agent are both ignored when your own file has either for it.
- Its `route: false` is ignored.
- A model it adds is never used while you have a limit set. It can add 100 at most, and none whose name holds a name of Claude's models or yours, or is part of one.
- It can't rank a name that your session, your variables or your own rules use for a model, nor one that the calling agent runs on, nor a word such as `none` or `default`. Nor can it rank one that stands in your settings under `model`, `fallbackModel`, `advisorModel`, `modelOverrides` or `modelSettings`. Such a name counts as one the router can't place, as it does without the file. So where an agent runs on a model that only this file ranks, a `level` raises none of the agents that it starts. A name that stands only in your `availableModels` it can rank, and a `level` of yours then goes by that rank.

A project's other files can put an agent on a weaker model: its agent files, and variables such as `CLAUDE_CODE_SUBAGENT_MODEL` in its settings. `min_tier` holds against both. Where a project's model lists would lower a call, it runs on your session's own model, if that is inside your limits. The exception: with no model on the call, an agent runs on the one its file names, where those lists leave that open.

`/model-router models` lists what a file had wrong, such as a misspelt key, or a comma too many, which drops the whole file. It names a rule's model too, such as `opuss`, that is no name or ID of Claude's models and that no setting of yours names. That rule still holds. It also names a file that can't be read or is too big, which is over 4 MiB for yours and over 64 KiB for a project's. And it lists what projects asked for in the last 7 days and didn't get. [Where mods are blocked](#where-mods-are-blocked) there is no such command, and nothing tells you of a mistake in a file. To accept a project's rule in full, copy it into your own file.

## Fix a surprise

Start with `/model-router explain`, and give it what the call named: `--agent NAME`, `--model MODEL`, `--effort EFFORT`. The pane shows an agent's full reason when you click the agent or press Enter on it.

| What you see | Why, and what to do |
| :- | :- |
| Claude starts no agent | That is Claude's own choice. Ask for agents in your prompt. They suit a lot to read for a short answer, parts that don't need each other, and a fresh look at finished work |
| An agent ran on Sonnet or Haiku and you wanted Opus | Claude took the work for a search or a run of checks, or for work that written rules, given files or a clear brief settle. Say "Use opus for this.", add a rule for the agent, or set `min_tier` |
| Claude never picks a cheaper model | Claude may have had no work for one, or it has no guide because [there is nothing to choose](#the-guide-claude-reads). `/model-router policy` prints the guide where there is one |
| A project's rule or agent file names a stronger model than your session's, and the agent doesn't get it | With no `max_tier`, a project raises no agent above your session's model, or a stronger one that this turn runs on. Set `max_tier` to the model you allow |
| An agent runs on a stronger model than you want | Claude or the agent's file named it, or it is a [redo](#redo). Set `max_tier` |
| An agent runs at a lower effort than your session, or than the level you saved for its model | Nobody chose an effort for it, so Model Router holds it to `high`, or to what [`agent_effort`](#effort) says. Ask for the effort in your prompt, put it in the agent's file, or set `agent_effort` to `session` in your [override file](#override-files) |
| Every agent runs on one model | `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is `1`, and the model is in `CLAUDE_CODE_SUBAGENT_MODEL`. Unset both. With the second alone, only agents that nothing names a model for run on it |
| "… can't start" | The message names the setting that would run the agent outside your limits, or the list that leaves no model open. Change that one, or `max_tier` or `min_tier`. Where a project's file holds it, the message names the file, and the same setting in your own `settings.json` [lets the agent start](#a-projects-model-settings-under-a-limit) |
| "this folder's … can't be read" | You set a limit, and a project's settings file that can't be opened could hide a model setting. Make the file readable. Where the mod runs, Claude Code's read of it failed or took too long, so try again first. With "(too much in it)", its models, variables and hooks come to over 1,000 entries or 100,000 characters, where one hook can make four entries. No real project has so many, so look at what it holds |
| "its check of this call failed or took too long", or "its check of this agent's next request …" | You set a limit, and the mod couldn't tell where the agent would run. Try again. If it goes on, look for very long files in this folder's `.claude` |
| "Model Router stopped this agent before its next request" | Claude Code moved the agent to a model outside your limits, and none inside could take over. Start it again with a model inside them. If the message names a `fallbackModel` chain, that moved the agent to a model stronger than your session's. Look at the chain in the project's settings |
| "resting after failed calls" | Two calls in a row failed because the model isn't available to you, or Claude Code twice ran another one in its place. It is tried again after a day, or at once with `/model-router models reset`. After the day, one more failure rests it for another. A model rests only for the provider and address where it failed, and never for calls from a conversation or agent that runs on it. Where your limits leave no other model, agents still run on it, and the pane says so |
| An agent fails with "Overloaded" | Claude Code had tried again several times by then. The router doesn't rest a model for that, since an overload passes. Set [`fallbackModel`](https://code.claude.com/docs/en/model-config#fallback-model-chains) in Claude Code to the models that take over. Under a limit, a chain given with `--fallback-model` counts as well, and only its models inside your limits take over. [Where mods are blocked](#where-mods-are-blocked), an agent that a model outside your limits takes over stops at its next tool call, so name only ones inside them. Where a limit held the agent on another model, Claude Code's error can still name the agent's own. The pane names the one that was asked |
| Claude keeps going to run a test when it seemed done | An agent changed code that nothing had checked, or what ran [doesn't count as a check](#what-counts-as-a-check). Set `verify_gate` to `false` to stop it |
| An agent's shell changed files and no check was asked for | Such changes are found through Git, and [some go unnoticed](#files-changed-by-a-shell-command). Outside a Git working copy all of them do |
| An agent forgot its task after `/clear` | A fault of Claude Code's that comes with any `SubagentStop` hook, and Model Router has one. Give the agent its task again. Before you clear, let agents in the background end first |
| `haiku` runs an older Haiku | Your cloud provider's alias does that. [Set the version](#third-party-providers) |
| `session_routing` is on, and your conversation stays on your session's model | Type `/model-router`. The line "Session routing is" says why, and without that line the option or the routing is off. A conversation that had an answer before the option acted, as when you had just installed or updated the plugin, stays there until you type `/clear`. `auto` acts only [where nothing names a model](#session-routing), on Opus 5.6 at `medium` effort or below: for other sessions set `always`. If you picked a model for this session, type `/model-router on`. |
| Your conversation runs on Sonnet, and you want your session's model | [`session_routing`](#session-routing) took your prompt for ordinary work. Name your model in the next prompt, in a sentence of its own: "Use opus for this." `/model-router off` works too, but it also ends your limits until `/clear`. In a terminal or VS Code you can also type `/model opus`. Choosing your session's model in an app's picker [changes nothing](#what-comes-before-session-routing). To end session routing for good, set the option to `off` |
| The pane doesn't show | The terminal is narrower than 144 columns, or you closed it in this window. Press **open the pane** above the prompt, or run `/model-router view` |
| `/model-router` runs `/model-router:route`, or Claude answers it as a prompt | The mod isn't loaded. See [Where mods are blocked](#where-mods-are-blocked) |
| "Model Router is off in this session", or "Model Router's check failed at this prompt" | Mods are blocked and Node.js is missing or too old. [Install Node.js 18 or later](#without-nodejs). With one that is new enough, the second message means that this check failed or took too long. If new sessions show it too, the log of `claude --debug` says why |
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

You see these in a terminal, the desktop app and VS Code. They are drawn for you alone: Claude doesn't read them and they cost no tokens. Routing works without them in `claude -p`, in the Agent SDK, and in a session you steer from a phone or claude.ai through Remote Control, whose terminal goes on drawing them. In the desktop app, a WSL session runs no plugin, and an SSH session runs only those installed on the other machine ([where mods run](https://code.claude.com/docs/en/plugins/mods/overview#where-mods-run)).

### The status line

One line under the prompt, or above it in VS Code. While the sidebar of the desktop app is open, the line is behind a `+1` button there. In a terminal it stands below a status line of your own, where that leaves it a row:

```text
▁▃▅▇ routing on · 2 working · 1 failed · 4 done · $0.633 est.
```

An app can cut this line short, so there it starts with what failed: `1 failed · 2 working · $0.633 est. · 4 done`. "Routing on" stands there only until the first agent, and "routing off" always. In a narrow terminal it leaves out what is done, then the cost. Where that doesn't fit the rows it has, as in a low window or under a status line of your own, it says how many more there are: `2 failed · 1 stopped · 19 more`. Those that are done count there too. An agent whose end isn't known counts only in the cost.

While [session routing](#session-routing) has your conversation on another model than your session's, the line names that one, as in `▃ Sonnet 5.6 answers`. That stays however narrow the terminal is, and in an app it comes first. In a low terminal Claude Code can leave the whole line out while the pane is open. The first line of the pane then names the model, where it has the room.

Where the router refuses every call, such as when a variable forces all agents onto a model above your limit, the line says "no agent can start", and the pane says why and what to do.

### The line under an Agent call

```text
⏺ Explore(find the webhook endpoint)
  ▁ Haiku 5.5 · from Opus: it only finds and reads · medium effort · 21s · $0.004 est.
```

It gives the model, why, the effort, and once the agent has run, its time and cost. "from Opus" means the call would have run on Opus without the router, or that the agent was moved off Opus after the call. With routing off there is no line. Nor is there one under a call from before a resume, or under one more than 50 calls back whose agent has left the pane.

| Why | What happened |
| :- | :- |
| Claude picked it | The call named the model |
| a rule picks it, a rule leaves it alone | A rule in an [override file](#override-files), or `unnamed` there, sets it. Or a rule sets its least [level](#the-ladder), or keeps the router off this agent |
| the agent's own model | The agent's file names it, or it is one of Claude Code's own agents that has a model |
| it only finds and reads | The built-in Explore went to Haiku |
| its conversation's model | It runs on the model of the conversation that started it |
| your session's model | It runs on that one, though [`session_routing`](#session-routing) has your conversation on a weaker one |
| its file wasn't read: too many agent files | It runs there too, since the project has more agent files than [Model Router looks at](#who-decides-the-model). The file may name another model. If you want that one, have the call name it |
| Claude Code's own choice | Explore in a Fable session, where `haiku` is an older version. Claude Code runs it on Opus or on Fable, by how you connect |
| your limit is Opus, your minimum is Sonnet | `max_tier` or `min_tier` moved the call there, or the requests of a fork, of a skill's agent or of an agent that a rule leaves alone |
| not allowed here | `availableModels` or `deniedModels` closes that model |
| your minimum can't be held here | No model from `min_tier` up is open to this agent, or [none is sure to run](#organization-allowlists) as itself |
| no other model is allowed here | Model lists, limits and settings leave no model that this call can name, so the agent runs on its conversation's. One with `route: false` is stopped instead |
| set to another model here | A setting or variable runs that model as another one, which is outside your limits or, with no `max_tier`, stronger than your session's |
| a project's file can't raise it higher | A project's rule, agent file or settings asked for a stronger model than [a project may set](#override-files) |
| the default for agents | `CLAUDE_CODE_SUBAGENT_MODEL` sets the model of an agent that nothing else names one for |
| set for every agent | `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is on. `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` does the same for every workflow agent |
| its file can't be read here, this folder's settings can't be read | Model Router can't see what the file says, so the call stays as it is. An agent's file is then one of your own or a plugin's, or a project's that can name no model above your session's |
| its conversation's model isn't known | Model Router can't place your session's model, as with some gateways. `session_family` in your [override file](#override-files) tells it |
| your limits don't know the model Claude named | The call named one Model Router can't place, so it runs on one that is inside your limits |
| a second try, one step up | It is a [redo](#redo). It can also say "no step left", or what else decided it, such as "your limit is Sonnet" |
| resting after failed calls | The router went around a model that [wasn't available](#fix-a-surprise) |
| moved after the call | The call went out for the model after "from", and the agent runs on another one. Claude Code's own `fallbackModel` does that. So does a limit you set while the agent works, and a model list that has the model under [an ID that doesn't open it here](#organization-allowlists) |

Each family has one mark and one color: `▁` Haiku, `▃` Sonnet, `▅` Opus, `▇` Fable, and `◆` for any other. A terminal without UTF-8, the Linux console and a plain Windows console window get `.`, `o`, `O`, `@` and `?`. The desktop app and VS Code draw bars, from one filled for Haiku to four for Fable, or a diamond.

When Claude Code folds several background agents into one row, the line is missing. The pane still lists them. In a terminal and in VS Code's Focus view, Claude Code's own list of agents names each one's model too, in front of what it does.

### The routing pane

The pane opens with each session that has you at the prompt, a new one or one you resume. In a terminal Claude Code shows it on its own only from 144 columns on, or from 110 once you have opened it yourself, until you close it with the cross in its corner. The button **close** and `/model-router view` leave that as it is (measured by hand on 2.1.358). Closing it counts for that window alone, where it stays closed over a `/clear`, a compaction and a `/resume`. No option keeps it closed in new sessions.

While the pane isn't on the screen, a line above the prompt brings it back:

```text
▁▃▅▇ Model Router  [ open the pane ]  Ctrl+X, Tab, Enter
```

Click the button, or press Ctrl+X, then Tab, then Enter. The line names these keys only in a terminal without fullscreen rendering, where a click doesn't reach the button. It goes as the pane comes. In a terminal, Ctrl+X, then Ctrl+A folds away what plugins show above the prompt, and brings it back. In a low terminal the line can go while agents work, since Claude Code needs the rows for its own list of them. `/model-router view` works then too (measured by hand on 2.1.358, with four agents at 80 by 24).

The pane looks like this, with figures that are made up:

```text
▁▃▅▇ Model Router                                          routing on
This session: ▅ Opus 5.6, medium effort

▗▄ ▄▖ Haiku             Sonnet     ▀▜██▛▜ Opus         ▗▄█▘  Fable
 ▄█▄  asleep     ▐▙▄▄▟▌ asleep      ████▝ asleep     ▄▄███▄▄ no agent
▐▆█▆▌ 1 $0.004   ▐▆██▆▌ 1 $0.061   ▐▆██▆▌ 1 $0.412    ▐▆█▆▌

3 done                                                    $0.477 est.

✓ review the retry design                            4m 23s    $0.412
  ▅ Opus 5.6 · its conversation's model · medium effort

✓ fix the flaky webhook test                         1m 37s    $0.061
  ▃ Sonnet 5.6 · Claude picked it · medium effort

✓ find the webhook endpoint                             21s    $0.004
  ▁ Haiku 5.5 · from Opus: it only finds and reads · medium effort

Costs are Claude Code's own estimates.

[ turn routing off ]   [ look: cast ]   [ close ]   Ctrl+X, then Tab
```

| Part | Shows |
| :- | :- |
| The top | Whether routing is on, your session's model and effort, and your limits. An app that opens a session again tells no plugin its effort, so there the pane leaves it out until your next prompt. With routing off a terminal leaves the limits out, and an app strikes them through |
| The models | How your agents are spread over the models, in the [look](#the-looks) you chose. Beside each figure, or at the end of each line, stand the number of agents and their cost. Agents on any other model share the name Other. A model out of use says why in place of that. "Not used while a limit is set", or "a minimum", is said of one that [only a project's file adds](#override-files) |
| What needs you | Routing being off, no agent being able to start, a `min_tier` stronger than your `max_tier`, or a model that rests after failed calls |
| The agents | State, task, time, cost, model, reason and effort. [How the list folds](#many-agents) says which come first and what a low window leaves out. A click, or Enter, shows the full reason, what the agent is doing, its type, when it ended, how many runs it had and its tokens in use. VS Code has one **Show details** button for all |
| Buttons | Turn routing on or off, go to the next [look](#the-looks), try a resting model again, and in a terminal close the pane. A low pane there has only those that fit. With many agents in a window of 80 by 24 that is **look**, beside the counts and the cost |

In a terminal, press Ctrl+X, then Tab until the agent or the button is marked, then Enter. A click works too in fullscreen rendering (`/tui fullscreen`), but not in the classic one, which draws the pane above the prompt. Clicks on one button less than half a second apart count as one there, and Enter has no such limit (measured by hand on 2.1.358). Shift+Tab goes the other way, and Escape goes back to the prompt. Minimized in the desktop app, the pane is one line, with the counts and the cost and no button.

The marks are `●` working, `✓` done, `✗` failed, `■` stopped, and `○` waiting, or its end isn't known. Where Haiku's mark is `.`, they are `*`, `v`, `x`, `#` and `~`. Failed and stopped have a color of their own, and working and waiting their model's. A done one has none in a terminal, since some themes give Opus the red of a failure. Words have no color there either, as some shades can't be read on the pane's ground.

In Claude Code's screen reader mode (`claude --ax-screen-reader`) the pane, the lines and the answers are plain text, with a word for each state, each value of a table after its head, and nothing that moves. The pane is read out whole, however low the window is, and its button **seen** says "mark failed and stopped agents as seen". In place of the line above the prompt you hear once in a session that the pane is closed and what opens it.

Costs are Claude Code's own estimates and not your bill. "At least", or `>` before a cost, means that the cost of one agent or more isn't known. That of a workflow's agent never is, since Claude Code gives no estimate for it. "No price" means Claude Code has none for that model: what it works out at another model's rates is in none of these sums, nor in those of `/model-router usage`. After a resume or a restart of the desktop app the pane starts empty, and after `/clear` it lists only agents that still work. `/model-router usage` still counts the agents from before.

#### The looks

A look is what the pane draws over its list. The agents in the list, their order and the buttons are the same in each. So is what the desktop app shows of a minimized pane, and what a screen reader reads. The marks before the agents can differ. So can the start of the line under a terminal's prompt: `night` has its lit windows there, and `tide` a small curve.

| Look | What it draws |
| :- | :- |
| `cast` | Four small figures, one for each model, the weakest on the left. [What they do](#the-cast) says how your agents are |
| `night` | The night shift: a house with a floor for each model, the strongest on top. [Its windows](#the-night-shift) are the agents |
| `board` | Large numbers for what works, failed, is done and what it cost, then each model's sums. In a terminal it also says what happened last. What changed flips for less than a second. Its list is a table. In a terminal the numbers and the table need a pane of 57 columns, which stands beside your conversation in a window of 129 or more. In an app the table needs 40 |
| `tide` | [The tide](#the-tide): the session as a curve over time, the newest at the right. It is as high as agents worked at once, with an area for each model |
| `ladder` | [A line for each model](#the-ladder-look), the strongest on top, with a mark for each agent on the one it runs on |

The button **look** names the one that is on, and a press goes to the next. In a low pane with no room for the name, a notice says which look you came to. It changes at once, also while agents work. After Enter the focus stays on the button, so you can press Enter again. An hour that you opened stays open. `/model-router look` does the same where no pane is open, and with a name it goes to that one. Either saves the option [`look`](#options), so your next sessions start with it, also where you close the window right after the press. Other open ones follow once they read the settings again. The desktop app and VS Code don't let a plugin save an option, so there `look` goes on naming the old one. Model Router keeps your choice itself instead, and it counts in new sessions until you give `look` another value. Where the look can't be kept either way, it holds for this session alone, and a line says why.

Each look holds still where you asked Claude Code (**Reduce motion** in `/config`) or your system for less motion. VS Code's own setting for that doesn't reach a plugin's pictures. A terminal also holds a look still while its window isn't in front. In an app the marks beside the agents stand still while more than eight work.

##### The cast

- **Awake, in color:** an agent works on that model. Now and then the figure makes a small move.
- **Asleep, in gray:** no agent works or waits there. After one was stopped, the figure keeps its color until you press **seen**.
- **Bent, with crossed eyes:** an agent failed there. The figure stands up while another agent works on that model, and then bends again. The button **seen** ends that. It is there as soon as [an agent failed or was stopped](#many-agents): over those agents, beside the counts or among the other buttons.
- **A small parcel over their heads:** the router moved an agent. The parcel goes from the model it would have had to the one it got.
- **A hop:** an agent started there or ended well.

The figures move for a moment when an agent starts, is moved, ends or fails, and else only while one works. Four bars stand for the models in one line, as in `▅ Opus`. Under a terminal's prompt those of the models at work have color, and the others are gray.

Beside each figure stand its agents at work, failed, stopped and waiting, then their number and cost. A pane with little width has these words under the figures. One with few rows has each model as a line, or all in one. So has a terminal without Unicode, where Haiku's mark is `.`.

##### The night shift

The house looks like this, with made-up figures:

```text
        ──────────────────────────────────────────
▇ Fable  │   │   │ no agent                     │
         │   │   │──────────────────────────────│
▅ Opus   │   │   │ ▆ ▆ □ □ □ □ □ □ □ ✗ □ □ +26  │   38   $257.10
         │   │   │──────────────────────────────│
▃ Sonnet │   │   │ □ □ □                        │    3     $2.13
         │   │   │──────────────────────────────│
▁ Haiku  │ ▗▟█▙▖ │ ▆ □ □ □                      │    4    $0.382
         │ ▗▙█▟▖ │                              │
        ──────────────────────────────────────────
```

- Each window is one agent, the one that started last at the left. A lit one works. A dark one is done, or you have pressed **seen** for it. `✗` failed, `▬` was stopped, and `▂` waits. Without Unicode they are `*`, `.`, `x`, `#` and `~`.
- The house keeps its size. Where a floor has more agents than windows, those at work and those that failed keep theirs as far as they fit. `+26` counts the agents that have none.
- As an agent starts, the porter's lift rides to its floor and its window lights up. For an agent that was moved, he first goes to the floor its call would have run on, and a line shows the way. The light goes out when the agent ends, and flickers when it fails. Then nothing moves.
- Before the first agent each floor says what work its model gets. In a narrow house those words stand under it.
- With fewer rows, each floor has one. With still fewer, the house is one line that counts each model's windows by kind. An app shows the same house, or in a narrow pane a line with each model's agents. There a floor says what its agents cost once none of them works.

##### The tide

A session of three days looks like this, with made-up figures:

```text
At most 3 agents at once
                    ┊   ✗ ■         ┊
      ✗■  ██ ✗ █■   ┊  ▒▒ ███  ▒ ✗  ┊    ✗ ■         ▒▒ Fable    5   $45.00
   ▃▃▃▃▃▃▃██▃▃▃█▃ ▃▃┊ ▃▒▒▃███▃▃▒▃▃  ┊ ▃▃▃▃▃▃ ▃ ▃ ▃▃  ██ Opus    53  $212.00
   █▒▒███████████ ██┊ ████████████  ┊ ██████ █ █ ▒▒  ██ Sonnet  21    $6.30
  ▅▅██▅▅████▅██▅▅▅██┊▅▅█████▅██▅▅█▅▅┊▅▅██▅██▅▅▅▅ ██  ██ Haiku   11   $0.220
  ███████████████▒██┊███████████████┊███████████▁██
  26 Dec 09:02  16h idle        16h idle        now
```

- The line on top gives the scale of the height, the line under the curve that of the time. Each column is as high as its busiest moment.
- A pause in which nothing ran is left out where it would take the room of the rest. A thin line stands for it, with its length under it where that fits.
- `✗` is a failed agent and `■` a stopped one, over the time when it ended. Where two share a column, the one that you haven't seen counts, and a failed one before a stopped one. Once you press **seen** they turn gray.
- Fable's area has a pattern of its own, since its color is near Sonnet's. Where `NO_COLOR` is set, each model has one, and without Unicode each has its mark.
- The router knows when an agent ran only while it has the agent on record. The top line counts those that are missing, and the curve begins where the record does.
- As an agent starts, ends or fails, the right edge goes to its new height and a small wave runs back from it. For an agent that was moved, a line beside the names shows from which model to which. Then nothing moves.
- A narrow pane has the models in a line under the curve, without those that no agent ran on where they have no room.
- With fewer rows the curve is lower, then one line. An app draws the same curve as a picture.

##### The ladder look

Before the first agent each line says what work the model gets, unless routing is off or no agent can start. Then it has a mark for each agent on the one it runs on. An agent that was moved hangs from the model it would have had. Where the marks have no room, a heavy bar shows the share of the agents that ran there, with a mark at its end for each at work. A long name is cut. A narrow pane leaves the cost out, and so does an app while an agent works. Once an agent ran on a model out of use, or was moved off or past it, its line is dashed.

#### Many agents

After a long session the pane looks like this, with made-up figures again:

```text
▁▃▅▇ 1 working · 1 failed · 43 done · $259.61 est.          routing on

▗▄ ▄▖ Haiku             Sonnet     ▀▜██▛▜ Opus         ▗▄█▘  Fable
 ▄█▄  asleep     ▐▙▄▄▟▌ asleep      █▜▛█▝ ● 1 ✗ 1    ▄▄███▄▄ no agent
▐▆█▆▌ 4 $0.382   ▐▆██▆▌ 3 $2.13    ▗████▖ 38 $257     ▐▆█▆▌

● review the retry design                               17m 45s     $8.91
  ▅ Opus 5.6 · its conversation's model · medium effort

Failed or stopped                                                [ seen ]
✗ test every option in the real program  failed  ▅ Opus 5.6   8m 23s   $13.29

✓ find who calls parseConfig                     ▁ Haiku 5.5  1m 12s   $0.074
✓ fix the flaky test of the payment mo…          ▅ Opus 5.6  28m 47s    $6.30

▸ 14:00 to 14:45  6 done                                           $37.35
▸ 13:00 to 14:00  5 done                                           $15.00
```

- Agents at work stand on top, and stay there while you scroll the rest. Where they leave the rest too little room, they scroll too.
- Agents that failed or were stopped come next, and stay until you press **seen**. That button is there as soon as there is one, but in a very small terminal. Of many, the last 10 or so stay, and the older ones fold with the rest.
- Then come the others, the one that ended last first. As many as fit have a line each, with a long task cut. A click shows all of it.
- What has no room is folded into a line for the hour it ended in, or for the day where that is over 11 hours ago. The line counts how those agents ended and what they cost. A click opens it and brings it into view.

So each agent has a line or is counted in one. The pane keeps lines for about 30 agents, and more while more than 15 are at work. An open hour also lists the older ones, 200 at most in a terminal and 100 in an app, and counts the rest.

Where the agents need the rows, the line on your session and your limits is left out first. The figures or the ladder then shrink to a lower picture. They go where the agents at work need the rows. What needs you goes last. Where the list still doesn't fit, it scrolls, with a line under it that counts the rows out of sight. An app with few rows, such as VS Code's side bar, puts the agents before the figures or the ladder. It gives only the model, the minutes and the cost of each there, until you show the details.

### Switch routing for one conversation

`/model-router off` leaves every call as it is from the next one on, and ends your limits, [session routing](#session-routing) and [`prompt_effort`](#effort-for-each-prompt) too. An agent at work mostly [keeps its effort](#effort) until its turn ends. After that the router holds only an effort it [set itself](#effort), as for a redo. `/model-router on` turns it back on, even over a saved `off`. With session routing it also lets your prompts choose again after [you picked a model](#session-routing). The switch belongs to the conversation: a resume keeps it, a rewind puts back the one that stood there, and `/clear` drops it. To make it last, set `routing_mode` in `/config`.

## Commands

`/model-router` takes these. The answer is for you alone, and costs no model turn. Typed while Claude works, it runs once the turn ends. The buttons in [the pane](#the-routing-pane) work at once.

| Command | What it does |
| :- | :- |
| `/model-router` | Routing on or off, your limits, the session's model and effort, how `session_routing` and `prompt_effort` stand for this conversation where they are on, and this session's calls |
| `/model-router on`, `off` | [Switches routing](#switch-routing-for-one-conversation) for this conversation |
| `/model-router view` | Opens or closes [the pane](#the-routing-pane) |
| `/model-router look [name]` | Goes to the next [look](#the-looks) of the pane, or to the one you name, and saves it |
| `/model-router usage [days]` | The estimated cost in all, the runs and tokens of each model, and for each agent its calls, those of them changed or refused, its models and its cost, over 7 days or the number you give. Of more than 12 agents the 10 dearest have a row each, and one row adds up the others. Where [session routing](#session-routing) acted, also the requests and tokens of your own conversations for each model, and of the requests that sorted your prompts, also for [`prompt_effort`](#effort-for-each-prompt). It goes back 180 days. After the first 100 agents on record, one row, `others`, adds up the rest, also with `--json` |
| `/model-router models` | Each model: open, outside your limits, blocked, or resting. Also what an override file or an option has wrong |
| `/model-router models reset` | Clears model health for every provider and address, so a resting model is tried again |
| `/model-router explain` | What one call would run on, and why. Add `--agent NAME`, `--model MODEL` or `--effort EFFORT`. Without the first it takes `general-purpose`. Put a name with a blank in quotes. The answers write such a name as `not a plain name`, since a repository can put any text there, and `usage` counts all of them in one row |
| `/model-router policy` | What an agent runs on when its call names no model, what a rule's level lifts a call to, and the guide Claude reads. With routing off, that every call is left as it is |
| `/model-router help` | Lists these commands |
| `/model-router:route [task]` | A skill, so it takes a model turn: Claude says which model fits the task, or hands it out. Only you can start it |

The first answer also says where your session runs below the setups that suit planning and handing out work: Opus or Fable at `medium` effort or higher, Sonnet at `high` or higher.

The effort in that answer is an estimate until the next request shows it. Claude Code names its agents only with a session's first request. Until then `explain` goes by the model and the effort in an agent's file of yours or the project's, as it stands on disk. It leaves out what no such file names, as for a plugin's agent, and what it can't read there, and says which of the two it did. It can't tell yet whether your `route: false` counts for an agent, since its file could be a project's. It then names only what holds both ways. Where it can't tell yet whether [`agent_effort`](#effort) will hold an agent's effort, it names the most the agent can get.

An agent can have more runs than calls there. `usage` counts as calls only those that the router chose for. A fork, a skill's agent and an agent that started while the routing was off have runs, tokens and a cost, and no call.

`usage` leaves out:

- a workflow's agent that still works as you quit
- the agents at work in a session that is killed, as with `kill -9`
- the cost of [a summary the router makes](SECURITY.md#what-it-sends) for an agent that it holds
- the summary that Claude Code makes when your own conversation is compacted
- your own conversation's requests, and those that sorted its prompts, from a turn in which an option of the plugin changed or the session was killed, up to that moment

### In a script

`usage`, `models` and `explain` take `--json`. In `claude -p`, Claude Code puts `model-router: ` before the answer, so cut it before you parse:

```bash
claude -p "/model-router models --json" | sed '1s/^model-router: //'
```

With or without `--json`, an answer there names a model that ran by its full ID, such as `claude-opus-5-6`. A limit, and the model that a call would run on, stand there by family, such as `opus`. Each JSON answer has a `schema` key. It can also have an `ignored` list, with each word the command didn't take, such as a misspelled one.

- **`usage`** (`model-router.usage/2`): `calls` counts the calls routed and `routed` those of them that it changed or refused. `failed_runs` counts the runs that the pane shows as failed, and `model_errors` the calls for a model that isn't available to you. `main` and `sorting` have the requests and tokens of your own conversations where session routing acted, and of the sorting, for each model, also that for `prompt_effort`. `unknown_price` and `no_estimate` name 100 agents at most, sorted by name. Where several days have more, those called most are kept, and `spend.more` counts the rest. `total_usd` and each `usd` have what Claude Code worked out at another model's rates in them, and `other_rates_usd` beside them says how much that is.
- **`models`** (`model-router.models/4`): `option_problems` and `config_problems` list the mistakes in your options and in a `model-router.json`. `likely_mistakes` has the rules whose model looks misspelt. The rows of `held_back` with `within_days` name 100 agents at most too, and `held_back_more` counts the rest.
- **`explain`** (`model-router.explain/1`): `agent_known` is `false` for an agent that no request has named yet, as in `claude -p`, unless it is built in or this plugin's own. The model and the effort in a file of yours or the project's then count as they stand on disk, and only what no such file names is left out. With `route: false` in your rule for the agent, `action`, `level`, `model` and `effort` are each `null` where they go by whose file it is. `model` is also `null` where no agent runs, as for a call that is refused, and where the router can't tell the model: your lists may close it, or the router doesn't know its name, as with some gateways. `reason` says which.

Where the plugin's record can't be read, `usage` and `models` have an `error` that says why. The first then has no figures, and the second shows no model as resting. Where Claude Code can't write the record, as with a full disk, `usage` has an `unkept` that says why. Runs can then be missing from its figures.

## Session routing

**This is on by default, at `auto`.** It is for small and hard jobs in an Opus session, each in a conversation of its own, that you don't want to sort by hand. In [our benchmark](BENCHMARK_OPUS_5.6.md) of single requests to `claude -p` it won against Opus alone: with the option at <!--f setting-->`always`<!--/f--> a task cost <!--f saved-->25% less<!--/f--> on average. <!--f ran-->The measured build sorted prompts as this version does. `auto` sorts the same way where it acts.<!--/f--> Plain Sonnet was the cheapest, so if it is good enough for all your work, type `/model sonnet`: `auto` then leaves your conversations alone. Sessions at a terminal or in an app weren't in that benchmark, and neither were conversations with many prompts. [This is what we know of those](#what-to-know-before-you-rely-on-it).

With `session_routing` on, Model Router also chooses the model of your own conversation, and never one above your session's. So in a Sonnet session hard work stays on Sonnet. Set it in [`/config`](#configuration), where `off` keeps all your conversations on your session's model. It has two ways to be on:

- **`auto`**, the default, is for you if you never changed Claude Code's default and it is Opus 5.6 at `medium` effort. It acts only on that model at `medium` or below, in a session opened at a terminal or in an app, where nothing names a model. That means no settings file, no variable, no `--model` and no pick. Claude Code [passes over `ANTHROPIC_DEFAULT_MODEL`](https://code.claude.com/docs/en/model-config#set-a-default-model-for-new-sessions) where it is `default`, `inherit`, `opusplan` or `haiku`, so those name none. In every other session, and in `claude -p`, it does nothing. It also does nothing if you opened the app from inside a Claude Code session. On a newer Opus it waits for an update of the plugin. The desktop app doesn't tell the plugin which effort you chose before your first prompt. At `high` that prompt can still go to Sonnet, and the next one comes back to Opus. Our benchmark had that model at `medium` too. In the first session where it acts, a line says so. In a terminal, `Enter` in the `/model` list and `/model <name>` also save your pick for new sessions, so `auto` then leaves those alone too, until you choose the default there. Press `s` in that list to switch for this session only.
- **`always`** is for you if you saved a model or an effort above `medium`, or if your default is another model. It acts in every session but one that runs as an agent (`claude --agent`), also in `claude -p`, unless you [pick a model for that session](#what-comes-before-session-routing). A model that only a settings file or a variable names doesn't stop it.

**Some accounts start on another model**, and `auto` does nothing there. By [Claude Code's docs](https://code.claude.com/docs/en/model-config#default-model-setting), Claude Enterprise starts on Opus 5.5. Microsoft Foundry starts on Sonnet 5.6, and so does a `claude setup-token` token on a machine with no saved login. Some Bedrock setups start on an earlier Opus, and a gateway or your organization can set another model. On a Claude plan or Anthropic's own API, [fast mode](https://code.claude.com/docs/en/fast-mode#opus-5-6-and-fast-mode) starts new sessions on Opus 5.5 until you select Opus 5.6. To have your prompts sorted there, set `always`. On a cloud provider, a weaker model also needs [a variable or a list that names it](#what-comes-before-session-routing). Session routing wasn't tested with fast mode.

**Model Router can't see a default that no file on your computer holds.** That is one that your Claude Enterprise account [has on record](https://code.claude.com/docs/en/model-config#setting-your-model) from another computer, or one that [your organization set](https://code.claude.com/docs/en/model-config#organization-default-model). Where it is Opus 5.6, `auto` acts as if nobody had chosen it. Set `off` if you don't want that.

As you send a prompt, a short request to Sonnet sorts it by the work it asks for. The prompt goes to the model for that work:

- **Haiku:** one look or one command settles it, such as finding one thing or running the tests. It gets no changes to code: those it made in trials of ours, which aren't published, passed their tests, but a blind review found more serious faults in them than in Sonnet's or Opus's. Where your `haiku` is older than 5.5, Sonnet gets this work.
- **Sonnet:** ordinary work. That is building, changing, moving or migrating what you describe, a fault that comes every time and shows itself, tests for described behaviour and full lists. So are answers from files or logs, also by many rules or with many figures. Where your `sonnet` is 5.6 or newer, so is a review that says what is wrong and mends nothing, but for the kinds that the next line names.
- **Your session's model, or Opus in a Fable session:** work where a mistake would stay hidden, or where the way itself has to be found. That is security and access rights, code that threads or machines share, data that must survive a crash, and what hangs or fails only now and then. It is also a cause that the usual checks didn't find, a design, open research, making something much faster, a large piece of work that nobody has described, and tests that must catch faults nobody has named. Of reviews it is a search for security holes, one of access rights, shared state or crash recovery, and one that also mends what it finds. Every prompt in plan mode goes here too, and so does the rest of a turn once plan mode begins in it. In a Fable session, work that one model carries for hours by itself goes to Fable.

In doubt between two, the stronger one gets it. Sonnet sorts because Haiku took one prompt in five for easier than it was, in a test on 120 prompts, and Sonnet none. With prompts written to look easier than they are, 5 of 160 tries that needed Opus went to Sonnet. The sorting text has changed since. With today's, 2 of 286 answers on hard prompts went too low. None of these tests is published.

The prompt cache belongs to one model, so a conversation that changes its model pays for all of its text again. That sets how far it moves:

- The first prompt chooses freely, also after `/clear` or a compaction. Until then a conversation stays on your session's model if it had an answer before the option acted, as after you installed or updated the plugin. So does one that began with a prompt nobody typed, or with a skill that names a model.
- A later one moves the conversation only to a stronger model, and only when the prompt needs that. One that says the last answer is wrong needs at least the next stronger one.
- On your session's own model it stays.
- A prompt that you stop before any answer, or that no model answers, moves nothing.

A line tells you when the conversation runs on another model than your session's: "This conversation runs on Sonnet: ordinary work." The status line, the answer of `/model-router` and the pane say it too. Where no prompt chooses the model, or none can any more, `/model-router` says why. `/model` goes on showing your session's model, but in a conversation you resumed it shows the one the conversation was moved to. `/usage` prices each request by the model it ran on.

### What comes before session routing

- **A model you pick for the session:** with `/model`, in an app's picker or with `claude --model`, before the first prompt or later. It stands for that session, also through `/clear`, a compaction and a resume. With `always` a new session sorts your prompts again, also where Claude Code saved your pick. To let them choose again in the same session, type `/model-router on`. In a terminal, choosing the default in the menu of `/model` does that too. In VS Code it does so only after you picked another model than the default. If you pick in an app the model that your session already has, the mod isn't told, so that is no pick. In VS Code a typed `/model opus` is one. In the desktop app it isn't, so write "Use opus for this." there. The desktop app doesn't tell the plugin which model you chose before your first prompt, so that is no pick either. Name the model in that prompt: "Use fable for this." Your conversation then stays on it until `/clear` or a compaction.
- **A stronger model that a prompt names,** as in "use opus for this", also where you mean it for an agent.
- **A skill or command you type that names a model.** Its turn runs on that one. If it is stronger than the one before, the conversation goes on with it, or with your session's where that is weaker.
- **Your limits and your organization's lists.** A model they close is never chosen, except your session's own. Under a `max_tier` of `haiku`, Sonnet still does the sorting.
- **Your session's own model**, where the sorting fails, takes over 4 seconds or gives no clear answer. So it is too where your organization blocks Sonnet, or your session's model has a name without a family, such as `corp-max`. On a cloud provider or a Claude apps gateway, a weaker model is chosen only where an `ANTHROPIC_DEFAULT_*_MODEL` variable names it, or `availableModels` a version of it. If the chosen model gives no answer, your session's own gets the request and keeps the conversation, and a line says so. Where that one fails too, the fallback model you set for Claude Code gets the request. If you set a list, that can be its second one.

### What to know before you rely on it

- **It fits short conversations, one job each.** The first hard prompt moves a conversation to your session's model, or to Opus in a Fable session. The move pays for the whole text again, and the conversation doesn't go back to a weaker one. In a simulation of ours, which isn't published, 40 prompts in one conversation cost over a third less where none was hard, and hardly less with one hard prompt in ten. With one in four they cost about 2% more, so set it to `off` if your work is often hard. In [eight real conversations at `xhigh`](BENCHMARK_SETTINGS_2026-12.md#conversations), with the option at `always`, they cost <!--f settings_talk_always_times-->0.87 times<!--/f--> as much, but that isn't proven (98.3% range <!--f settings_talk_always_span-->0.68 to 1.12<!--/f-->). [Late in two long ones](LATE_ANSWERS.md) Sonnet solved 20 of 20 ordinary prompts, as Opus did. But 20 are few, and from ten tasks: it could still fail one prompt in seven, or more. Use `/clear` between jobs that have nothing to do with each other: the next prompt then chooses freely again, but Claude no longer has what it found out before.
- Your prompt goes to Sonnet at your own provider, with the text of a skill you typed, and over 8,000 characters without its middle. The end of Claude's last answer goes with it. Each prompt waits for this, until the conversation is on your session's model. With [`prompt_effort`](#effort-for-each-prompt) on, each goes on waiting there for its effort. It costs about <!--f sort_usd-->a quarter of a cent<!--/f--> and <!--f sort_time-->most of a second<!--/f--> each time.
- On the chosen model the conversation runs at the effort your settings save for that model under `modelSettings`, else at that model's own default, and never above your session's. With `prompt_effort` on, a prompt also has at most the level that this option chose for it there, unless [it leaves that model's effort alone](#effort-for-each-prompt). An effort for one turn holds on any model, as with `ultrathink` or a skill that sets one. Back on your session's model, its own effort is back too. Where plan mode or a failed request switches back in the middle of a prompt, that can wait until something new is said to Claude, such as your next message. Fable from 5.1 on, and Opus and Sonnet from 5.5 on, keep [the effort they began at](https://code.claude.com/docs/en/model-config#when-a-new-effort-level-starts) until then.
- Your agents don't change. One that runs "on your session's model" gets that model, and not the one the conversation is on. So does the agent of a skill, unless the skill or the agent's file names a model.
- A fork, a web search and the summary of a compaction run on your session's own model. The fork and the summary read the conversation there without its prompt cache. In a conversation you resumed, all three run on the model it was moved to.
- Claude Code resumes a conversation on the model of its last answer. Model Router goes on from your own model, also once you turn the option off. Without the plugin nothing does that. So the first time you resume such a conversation without it, name your model, as in `claude --continue --model opus`.
- While the chosen model is overloaded, Claude Code tries it again for up to a few minutes before your session's own gets the request. A model that [rests](#fix-a-surprise) is left out for agents only, so a prompt can still go to it.
- Claude learns which model a moved conversation runs on, and names that one as the co-author of a commit. Claude is told this beside the co-author line that Claude Code has it write. If you turned that line off or wrote your own, Claude isn't told, and still takes your session's model for its own. Where your organization [manages Claude Code](SECURITY.md#which-part-runs), Claude isn't told either, and a commit names your session's model. A Team or Enterprise login alone counts as managed.
- A prompt you type while Claude works joins the turn that runs, and moves nothing. Nor does an agent's report or a scheduled prompt, unless it runs a skill.
- `/model-router off` takes a conversation on a weaker model back to your session's with your next prompt, which pays for the whole text again. Under `auto`, so does an `/effort` above `medium`. It then stays there until `/clear` or a compaction, also once routing is on again or the effort is lower.
- It needs the mod, so it does nothing [where mods are blocked](#where-mods-are-blocked). The same holds in a session that runs as an agent, as with `claude --agent`.
- Where your organization [manages Claude Code](SECURITY.md#which-part-runs), sessions more than an hour apart save less, since the guide [stands in another place there](PERFORMANCE.md#in-context). There a compaction doesn't let the next prompt choose freely, but `/clear` does. A skill or command that you type there moves the conversation to your session's model.

### Effort for each prompt

**This is on by default.** With it Sonnet chooses how much effort each prompt of yours gets, so that you don't have to think about it. To keep every prompt at your session's effort, set `prompt_effort` to `off` in [`/config`](#configuration). In an Opus session each prompt you type then runs at `medium`, `high` or `xhigh`, by the work it asks for and whatever level the session has. Only a session at `max` keeps that for the hardest ones. The option never chooses `low`, and it changes no model. A line tells you the first time that a prompt gets more effort than your session has. Your prompt cache stays. Only a gateway that refuses an effort in a message can cost you one, once (see below).

| Level | The work it is for |
| :- | :- |
| `medium` | Day-to-day work with a clear scope, which is most of it. You describe what to build or change, or a fault comes every time and shows itself. So are tests for described behaviour, a review that only says what is wrong, a query, a script or a text, and looking something up |
| `high` | Work where a mistake would stay hidden. That is security and access rights, code that threads or machines share, and data that must survive a crash. It is also a design or a choice between ways, making something much faster, and what hangs, races or fails only now and then |
| `xhigh` | Long work whose way has to be found first: a cause that earlier tries or the usual checks didn't find, tests that must catch faults nobody has named, open research, and a large piece of work that nobody has described |

In doubt between two levels Sonnet takes the lower one. The levels follow [Claude Code's own advice](https://code.claude.com/docs/en/model-config#choose-an-effort-level) and [that of the API](https://platform.claude.com/docs/en/build-with-claude/effort#effort-levels). More effort often changes nothing: of [48 tasks of ours](BENCHMARK_SETTINGS_2026-12.md#48-mixed-tasks), one run each, 45 came out the same at `medium` as at `xhigh`.

**In `claude -p` it only lowers.** No prompt gets more than the session's own level there, since a script or a CI job has nobody who sees that it costs more. So in a run at `medium`, the default, it does nothing and asks Sonnet nothing. A program of your own that runs Claude Code with nobody watching, as with the Agent SDK, counts as that too.

**On another model it only lowers too.** In a Fable or Sonnet session above `medium`, an ordinary prompt runs at `medium` and a hard one at your session's own effort. At `medium` or below nothing changes there. [Session routing](#session-routing) says what is ordinary, under Haiku and Sonnet.

**What it saved in a session at `xhigh`:** [our benchmark of December 2026](BENCHMARK_SETTINGS_2026-12.md) ran an earlier build with two levels, `medium` for ordinary prompts and `xhigh` for hard ones. On Opus 5.6 a conversation of six prompts cost <!--f settings_talk-->25% less<!--/f--> (98.3% range <!--f settings_talk_range-->9% to 38%<!--/f-->). All 48 prompts in those conversations were solved, with the option and without it. On 48 single requests a task cost <!--f settings_task-->23% less<!--/f--> (97.5% range <!--f settings_task_range-->16% to 29%<!--/f-->). The sorting is counted in both. **Three levels weren't measured.** Prompts that ran at `xhigh` there can run at `high` now, which should cost less, but nothing shows how well they are solved.

**What it costs in a session at `medium`,** Claude Code's default on Opus 5.6: a prompt that Sonnet gives `high` or `xhigh` costs more than without the option, and each prompt costs its question. How much that is wasn't measured: the option never ran in a session at `medium`. The nearest we have is the earlier build with two levels. On those 48 requests a task cost <!--f settings_over_medium-->29% more<!--/f--> (95% range <!--f settings_over_medium_range-->15% to 44%<!--/f-->) than at `medium` without the plugin. It solved 48, against 46 or 47 by how one task is read. That is too close to prove better work. Without the plugin a task cost <!--f settings_medium-->40% less<!--/f--> there than at `xhigh`, and about as many were solved (46 or 47 of 48, against 47). So set the option to `off` if `medium` is good enough for you.

**What it can cost you at `xhigh`:** a mistake that nobody tells you of. Of 142 prompts that it lowered there, 1 left one. A loss of 5 or 10 in 100 on prompts that look ordinary and need care could still be hidden. Where a mistake would be dear, write `ultrathink` in the prompt: the option then leaves it alone.

**What else we didn't measure:** a session at `high` or `max`, another model, or a terminal.

- **Sonnet gets each prompt you type,** with the end of Claude's last answer, also while the conversation is on your session's model. That costs and takes the same as for session routing. Where that sorts the prompt too, the two questions go out at the same time, so you wait only for the slower answer. In a Sonnet session one answer counts for both. So it does in a Fable session, but not where session routing keeps that on Opus.
- **Session routing goes on beside it.** At `auto`, in a session at `medium` or below, an ordinary prompt still goes to Sonnet, and one that stays on Opus gets the level chosen for it.
- **A prompt that nothing chose a level for runs at your session's own effort.** That is one where Sonnet's answer fails, takes over 4 seconds or is unclear, and one typed while ultracode is on. A message that you type while Claude works isn't sorted either, so from there on that turn runs at your session's effort. One that waits until the turn ends is sorted like any other.
- **A turn that nobody typed goes on with the work before it.** An agent's report runs at the level of your last prompt, and at your session's own where that had none.
- **Outside an Opus session a prompt counts as hard** in plan mode, or where it names your session's model or a stronger one (in a Fable session also Opus).
- **What it leaves alone:** a skill or command that names a model. Where your organization [manages Claude Code](SECURITY.md#which-part-runs), also any other that you type.
- **A level that you choose stands.** That is one you set while the conversation runs, with `/effort`, in the menu of `/model`, with a key or in an app. A key can go unheard in rare cases, so type `/effort` where the level matters. It counts from your next prompt, since a turn [goes on at the effort it began with](https://code.claude.com/docs/en/model-config#when-a-new-effort-level-starts). It stands through `/clear`, until you start a new session. If you resume the conversation later, it stands only where `/effort` or the menu of `/model` set it after the last `/clear` or compaction. One that you set for that session alone is over then.
- **`/effort auto` gives it back,** but it also [clears the level you saved](https://code.claude.com/docs/en/model-config#set-the-effort-level) for that model. Your session then runs at the model's default, unless `CLAUDE_CODE_EFFORT_LEVEL` sets another, and the option acts again from your next prompt.
- **It changes a level that was there before the conversation began:** one from your settings, from `--effort` or from a variable. So it does with one that you set in an app before your first prompt, and with a default that your organization has on its account. Model Router can't tell these from a saved one.
- **`ultrathink`, a skill's own effort and a level that your organization set stand too.** No prompt gets more than a `maxEffortLevel` in your settings or your organization's.
- **It does nothing in a session that runs as an agent** (`claude --agent`), nor for a teammate in a terminal pane of its own.
- **It needs a newer model:** from Fable 5.1, Opus 5.5 or Sonnet 5.5 on. An older one would lose its prompt cache with each new effort, so there nothing changes. Nor does anything with `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` set, or where your organization blocks Sonnet.
- **It needs a model for ordinary work to be open,** one weaker than your session's, and in a Fable session one weaker than Opus. So it does nothing in a Haiku session, or with a `min_tier` of `opus`. Nor does it in a Sonnet session where your `haiku` is older than 5.5 or `min_tier` closes it. On a cloud provider a weaker model is open only where [a variable or a list names it](#what-comes-before-session-routing).
- **It stops by itself behind a gateway that refuses an effort in a message.** Claude Code then sends each new effort for the whole request, which can lose the prompt cache. Model Router sees that in the transcript by the second request, and leaves your effort alone from there on. That can cost you one lost cache, mostly while the conversation is short. The plugin remembers it for that gateway and model, so your next session loses none. Once the gateway takes such an effort, the option acts again from the second prompt of a new session. If the plugin was first loaded in the middle of a session, start Claude Code again: what it sent before that doesn't count. In a session that keeps no transcript nothing shows it, so set the option to `off` there.
- **It does nothing where your organization has a HIPAA configuration.** There [each new effort loses the prompt cache](https://code.claude.com/docs/en/prompt-caching#changing-effort-level). Claude Code tells the plugin of it, so it changes no effort and doesn't ask Sonnet for one, and you have nothing to set. [Session routing](#session-routing) goes on as it would. If Claude Code learns of it only after your first prompts, the option stops then.
- **Your agents keep the effort they would have without it.** `/model-router off` stops the option for the conversation, as it does the rest.

`/model-router` says how the option stands in your conversation, and why where it does nothing.

### When a safety classifier stops an answer

A safety classifier can stop Claude in the middle of an answer. Claude Code then asks once more. If that is stopped too, it [puts your session on another model](https://code.claude.com/docs/en/model-config#automatic-model-fallback), such as Opus 4.8 after Opus 5.6. It does so at once, or asks you first. For some models and some kinds of request it has none, and your prompt ends with an error.

- **Where a prompt chose the model that was stopped,** the second try goes to your session's own model, and the conversation goes on there. You read "Sonnet's answer was stopped. This conversation now runs on Opus, the session's own model." The start of the stopped answer can stand above the new one. Claude Code's own line about the stop can name Opus there, though Sonnet was stopped.
- **It stays there** until `/clear`, a compaction or a `/rewind` to before the stop, also after you resume it. Your next prompt then chooses again, and its answer can be stopped again. Where your organization [manages Claude Code](SECURITY.md#which-part-runs), a compaction leaves it there. A model that you pick with `/model` stands as always.
- **Where your session's own model is stopped,** on the first try or the second, Claude Code does what it does without the plugin. If it goes on with another model, your session stays on that until `/clear`, or until you pick yours again with `/model`.
- **After such a change and a compaction,** Claude Code may not ask a second time. A prompt that is stopped on the model it chose then ends with an error, and your next one goes to your session's model.

## Who decides the model

![Who decides the model, strongest first: the force variable, your own words, your rule for the agent, the model the call or the agent's file names, the variable for agents with no model, then your session's own model.](assets/precedence.svg)

To choose a model yourself, use one of these places. A place higher in the table wins:

| Where | Good for |
| :- | :- |
| `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` set to `1`, with the model in `CLAUDE_CODE_SUBAGENT_MODEL` | Every agent on one model, but for a fork and the agent of a skill with `model: inherit`. No model is chosen then. The router still sets the effort of a redo or a rule's level, and [holds](#effort) the one that nobody chose |
| [Your own words](#asking-for-a-model) in a prompt | One piece of work |
| `agents.<name>.model` in your [override file](#override-files) | One agent, in every project, but not the agent of a skill with `context: fork`. A [`level`](#the-ladder) there sets only the least it runs on |
| `model` in the agent's own file | An agent you wrote. When Claude names a model too, the stronger one runs. `inherit` means your session's model, or that of the agent that starts it, and gives way to any model Claude names |
| `CLAUDE_CODE_SUBAGENT_MODEL` | All agents that name no model, except the built-in ones that Claude Code picks a model for by itself: `Explore`, `Plan`, `web-fetch`, `claude-code-guide` and `statusline-setup` |
| `unnamed` in your [override file](#override-files) | Subagents that still have no model, in a session on a stronger one, with [some exceptions](#override-files) |

With none of these, Claude picks by [the guide](#the-guide-claude-reads). If nothing names a model for an agent, it runs on your session's model. If another agent started it, it runs on that agent's model. The router never reads the brief to decide.

**The built-in Explore** only finds and reads, so it runs on Haiku when its call names no model. It stays on the model Claude Code gives it where your settings or a [cloud provider](#third-party-providers) make `haiku` a version older than 5.5, and where Model Router can't tell your session's model. To leave it there always, use `{"agents": {"Explore": {"route": false}}}`. From a Fable session that is mostly Opus.

**Your limits and [your organization's lists](#organization-allowlists)** hold whatever was picked. If that model is closed or resting, the next usable one up runs, as far as your session's own model, or for a call that an agent makes, as far as that agent's. A closed model can also give way up to the one that `CLAUDE_CODE_SUBAGENT_MODEL` names. Where nothing up to there is usable, the strongest one under it runs.

No call can move `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`, or `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` for workflow stages. An agent they would run outside your limits is refused, unless your organization's managed settings set them. [Where mods are blocked](#where-mods-are-blocked), a stage they run outside your limits stops after its first request, or without Node.js goes on.

An agent whose file the router can't find or can't read for sure, such as one given with `--agents`, keeps the model and effort its author chose, also where a project's `model-router.json` has a rule for it. Such an agent runs on your session's model in two cases: a project's settings could take it above that model, or its file belongs to the project and may name a stronger one. A model name the router can't place is left alone in a call, and in your own or a plugin's file. In a project's file it gives way to your session's model, as `default` does in any file. With `max_tier` or `min_tier` set, a name the router can't place is held inside the limits. There an agent whose file it can't find or read runs as if nothing named a model for it, inside your limits, even if its author chose a cheaper one. To keep the author's model, have the call name it, or set it under `agents.<name>.model` in your override file.

The mod looks at a project's `.claude/agents` folders, the nearest first: at up to 1,000 of them, with 5,000 entries (files of any kind and folders) and 4 MB of frontmatter in all. The agents of a folder that goes past that, and of those after it, run on the model that their call names. With none named they run on your session's model, or on one inside your limits, and the call's result says why.

[ARCHITECTURE.md](ARCHITECTURE.md#how-a-call-is-decided) has the whole order.

### The guide Claude reads

[Your first session](#your-first-session) shows what the guide says, and `/model-router policy` prints it as it stands for you. It stands under the list of agents, so a session carries it from the start. Where your organization [manages Claude Code](SECURITY.md#which-part-runs), it stands in the descriptions of two tools instead ([what that costs](PERFORMANCE.md#in-context)). It is about 1,700 characters long and holds for a script's `agent()` calls too.

The guide follows your settings. It hands work only to models inside your limits and lists that are weaker than your session's own. With the mod it also names your session's own, or the strongest your limits allow, for an agent on a weaker model that starts agents itself. Where it hands work to Opus, as in a Fable session, it leaves that out. It leaves out Haiku where your settings or a cloud provider make `haiku` a version older than 5.5. It isn't there when Claude has nothing to choose:

- routing is off, or only one model is open
- `CLAUDE_CODE_SUBAGENT_MODEL` is set to anything but `inherit`, or its `FORCE` variable is on. A message says so as the session starts
- it can name no model weaker than your session's, as in a session on Haiku, or on Sonnet where it leaves out Haiku

When you change the session's model or a limit, or switch the routing off or on, Claude gets the guide as it is then at your next prompt, or a note that none holds any longer. Where mods are blocked, a change from Opus to Sonnet brings nothing, as long as the last guide holds there too.

### Asking for a model

Say which model you want in your own words, and Claude names it on the call. That beats your rule for the agent and the agent's own file. `max_tier` and `min_tier` still hold, and `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` still wins.

The wording matters only on a [redo](#redo), where a rule or the agent's file names another model, and where a rule sets a [`level`](#the-ladder). Anywhere else the router keeps the model Claude names, inside your limits.

What counts is a plain order that puts work on a model, such as "use opus", "run the search on haiku", "use the code-reviewer on fable", "have opus review this" or "opus for the review". A refusal, a question about a model, a remark, a quote and anything in doubt count for nothing, so if your rule still wins, write "Use opus." as a sentence of its own.

Text that Claude Code marks as pasted counts for nothing either. In a terminal it shows as `[Pasted text #1]`. Put your own sentence before or after all of it. A short paste, of up to three lines and 800 characters, isn't marked, so it counts like typed text.

It holds for the rest of the conversation: whenever Claude names that model again, your rules and the agent files give way. `/clear` ends it.

It knows only English sentences.

### Effort

Claude Code gives an agent its effort. One that somebody chose comes first: on the call, in the agent's file, by the skill that runs, by the word `ultrathink` in your prompt, by the agent that started this one, or in `CLAUDE_CODE_SUBAGENT_EFFORT`. `CLAUDE_CODE_EFFORT_LEVEL` stands over all of them. Where nobody chose one, an agent on your session's own model takes the session's level. One on another model takes the level your settings save for that model, else that model's default, which is `medium` on the current ones. A level that a model doesn't have falls to the next one below it.

Model Router holds what nobody chose to `high`. So in a session at `xhigh` or `max` an agent on your session's model runs at `high`, and so does one on another model that your settings save a higher level for. With the mod, the hold never raises an effort. These keep theirs: workflow stages, teammates, a fork of your conversation, the agent of a skill with `context: fork` and the agents it starts, and an agent that your rule leaves alone with `route: false`. So does an agent whose file the router can't find or read. A fork that an agent starts runs at that agent's effort.

You chose `xhigh` and want it for agents too? For one piece of work, say so in your prompt: "Run the review at xhigh." For one agent, put `effort: xhigh` in its file. For all of them, set `agent_effort` to `session` in your [override file](#override-files). With `agent_effort` at `medium` they run at `medium` at most, which costs less still. On Fable, and on a model whose name the router doesn't know, that setting holds them at `high` instead.

`ultrathink` [raises the effort](https://code.claude.com/docs/en/model-config#use-ultrathink-for-one-off-deep-reasoning) of its turn to `xhigh` in some places only. Model Router holds no agent that starts in a turn whose prompt has the word, whether it raised the effort or not. With the mod that is so even where `CLAUDE_CODE_DISABLE_ULTRATHINK` turns the word off. Typed while Claude works, it counts from Claude's next step on.

Where your organization [manages Claude Code](SECURITY.md#which-part-runs), the mod isn't told what effort a skill sets. So once a skill runs there, the mod holds no agent that starts later in that turn.

From Fable 5.1, Opus 5.5, Sonnet 5.5 and Haiku 5.5 on, Claude Code keeps the effort an agent began its turn with until that turn ends or a skill is loaded into it. So `/effort`, or a new value of `agent_effort`, counts for an agent at work from its next turn on, such as after a message that wakes it. On an older model, or with `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` set, it can count sooner. One that started at `session`, or with routing off, keeps its effort.

An agent that ended and that a message wakes is held again. An agent can also go on without a message, such as when its own command in the background is done. With the mod it then keeps an effort that was chosen for the turn that started it, even one chosen after the agent began. The mod remembers this for the last 200 agents that ended, so an older one can run at your session's effort.

The default rests on [published tests](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6) of Opus 5.6, which gains about 2 points at most from `xhigh` over `high`, for about 1.6 times the cost. At `max` it gains more on some of them, for five times the cost and up. Older and other models can gain more from `xhigh`: on FrontierCode Opus 5.5 gained 8 points and Fable 5.2 gained 4, each for about twice the cost. If your agents run on one of those, or your session at `max`, and the best result matters more than the cost, set `agent_effort` to `session`.

[Where mods are blocked](#where-mods-are-blocked), the settings hooks see less of what an agent gets, so they lower its effort only where that is certain: for an agent that the main conversation starts on its own model. They leave an agent that another agent starts, one on another model, one started in a turn with `ultrathink`, and one started while a skill runs that sets an effort or whose file they can't find. What they set, an agent [keeps for good](#with-nodejs).

The router sets an effort of its own in three cases:

- a [redo](#redo) that needs more
- a rule's `level`, which brings that level's effort
- your `unnamed` setting

An effort on the call, in the agent's file or in one of the two variables beats a rule's `level` and `unnamed`. Any other, such as a skill's, doesn't: a `level` raises it where it is lower, and `unnamed` replaces it. With one of the two variables set, a redo adds no effort step of its own. Where only `CLAUDE_CODE_SUBAGENT_EFFORT` is set, a redo that stays on your session's own model is still lifted to your session's effort, whatever `agent_effort` says. `maxEffortLevel` in your settings caps every effort the router sets, and a `lockedEffortLevel` of your organization's takes the place of each.

## The ladder

A level is a model with an effort. A rule's `level` in your [override file](#override-files) lifts an agent to one:

| Level | Model | Effort |
| :- | :- | :- |
| `lookup` | Haiku | `medium` |
| `standard` | Sonnet | `medium` |
| `complex` | Opus | `high` |
| `hardest` | Opus | `high` |
| `frontier` | Fable | `high` |

An agent that already runs at that level or above stays as it is. A lifted agent gets at least the [effort](#effort) it would take over on that model, from your session or from the level your settings save. To change what a level means, set its `needs` or `effort` in your override file.

A new version of a model needs no update here. Calls name `haiku`, `sonnet`, `opus` or `fable`, and Claude Code picks the version. Only [`session_routing`](#session-routing) at `auto` waits for an update of the plugin: it acts on Opus 5.6 alone.

## Redo

When a check fails or a report has a gap, Claude sends the call again with "Redo:" in front of its description, and names no model. The new run gets more than the last one really had, whatever your session's effort is by now:

1. The last run was on a weaker model than your session's: the redo runs on your session's own model. In a Fable session it runs on Opus first, one effort step lower where the last run was above `high`.
2. It was there already: one effort step more, on Opus up to `xhigh` and on Fable up to `max`.
3. It was on Opus at `xhigh` or above: the redo goes to Fable, one effort step lower, in a Fable session or where your `max_tier` is `fable`. Else it gets more effort, up to `max`.
4. In a Sonnet or Haiku session, a run at `medium` or above goes to the next stronger model that your `max_tier` allows. With no `max_tier` it stays on your session's model and gets more effort.

On your session's model a redo never gets less effort than a first run would. An effort that somebody chose for it, on the call or in the agent's file, counts too where it is more than the last run had.

So in an Opus session at `medium`, work that began on Sonnet goes to Opus at `medium`, then to Opus at `high`. The order follows published numbers. On [FrontierCode](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6), a test of hard coding, Opus 5.6 at `medium` solves more than Sonnet 5.6 at `high`, for about 40% more. It also solves more than Fable 5.2 at any effort, for less. From `medium` to `high` Opus gains nothing there, and about 2 points on the page's two other charts. On some other tests Sonnet comes close to Opus, but this work has just failed on Sonnet.

The router can't tell skipped work, which more effort mends, from a wrong approach, which needs a stronger model. From Sonnet it takes the stronger model, the better bet for both. On Opus it adds effort first, since the only stronger model does no better there. In a Sonnet session `max_tier` at `opus` is what buys the better second try. Where a limit keeps agents off your session's model, the strongest model inside it stands in. A redo that names a stronger model than the last run had runs on that one, unless your rule sets the agent's model. So does one that names the model you asked for in your own words, a weaker one too.

The router finds the last run by its agent and description, once it has answered on one model all through, for 30 minutes and in the same session. It keeps [64 runs at most](SECURITY.md#the-description-of-an-agent-call). Where it finds none, the redo climbs from the run the call would get without the mark. A redo goes past your rule for the agent and the model in its file, so to keep agents off a costly model for good, set `max_tier`. Where `modelOverrides` may run the next model on the last run's one, the redo gets more effort too. Where a redo gets no more than the last run, Claude is told so. Workflow stages are never redone.

## The check before a turn ends

![The check before a turn ends: where an agent changed code and no check ran after that, Claude is asked once to run the project's own. Documents, data and Claude's own edits bring no ask.](assets/stop-checks.svg)

When an agent changed code and no check has run on it since, Claude is asked once, before the turn ends, to run the project's own check that covers it. Where none does, a change to security, data, a public API or concurrency goes to `model-router:reviewer`, and for any other Claude tells you that it is unchecked. The ask costs the check and one more answer.

In `claude -p` and the Agent SDK you get only the last message of a turn, so there the ask has Claude end with its whole answer again, in the form you asked for. With `--json-schema` no ask reaches Claude, and only the line beside the agent's report tells it to run a check first.

A run that reaches `--max-turns`, `--max-budget-usd` or `CLAUDE_CODE_MAX_TURNS` ends with an error, and the answer it already had is lost. So once a turn has used half of its turns, or the run half of its dollars, no ask comes. A check that takes more than the other half can still end the run, so leave room for it or turn `verify_gate` off.

Claude also reads a line beside an agent's report when the agent's shell changed files, with up to 8 names, and when work comes back unchecked. An agent of the types `general-purpose` and `claude` starts with a note on what counts as a real check, and to install no packages unless told to. The note also asks it to report what it assumed, and `Plan` gets that line too. With `verify_gate` set to `false`, all of this stops. Only the request to report what it assumed stays.

Each agent but a fork also reads one sentence as it starts: "For AI models, clear instructions are the exact key to unlocking their potential." Where the brief has it already, the router doesn't add it. With its first agent Claude reads once what a brief needs. That is the goal, the files, what done means, the check to run and the length of the report.

### What counts as code

Code is a file in a programming language, a script, SQL, Terraform, or a `.proto` or GraphQL file. So is a file that says how the project is built:

- `package.json`, `tsconfig.json`, `pyproject.toml`, `setup.cfg`, `requirements.txt`, `Cargo.toml` and `go.mod`
- `pom.xml`, `.gradle` and `.gradle.kts` files, a `.csproj` and its kin, `composer.json`, `Gemfile` and `Rakefile`
- `CMakeLists.txt`, `Makefile`, `justfile` and `Dockerfile`

Nothing else brings an ask, such as HTML, CSS, YAML, a document, data or an answer: ask Claude for a review where you want one.

A scratch file in the project brings an ask too, where an agent runs it, it fails and the agent removes it: a removed file can't be told from one that was moved. Where mods are blocked, that holds only for a file that a file tool made, and not for one from a shell command. Edits Claude makes itself bring no ask, also where [session routing](#session-routing) has your conversation on a cheaper model. The ask also waits while other agents still run in the background. A teammate that only waits for a message doesn't hold it back.

### What counts as a check

These count, in the main conversation or in an agent:

- a test runner, linter or type checker, such as `pytest`, `npm test`, `make check`, `ruff check` or `tsc`
- a script in the project that is named for a check, such as `run_checks.sh` or `bin/test`
- Python given on the command line or in a heredoc that asserts something or runs a test tool, and holds nothing that could write, such as `python3 -c "import app; assert app.total([1]) == 1"`
- running the changed file itself, or the package it is in. With the mod an agent's run of a file that Claude changed counts too. A script that an agent wrote to rewrite code is no check of the code it rewrote
- a review by an agent that read something and answered, and that has a word beginning with "review" in its name, such as `code-review` or `codeReviewer`

If your project's check isn't recognized, give it a name such as `run_checks.sh`, or run it through `make check` or `npm test`.

A check that failed counts too, since Claude then knows. So does one that failed for an agent's own agent, though only the agent that started that one hears of it. A check that an agent ran in a worktree of its own covers its work there alone. One in the project's own copy also covers what an agent changed in a worktree of its own, once that agent has ended, since its work is brought in there. So bring the work in before you check. These don't count:

- a failed check of an agent that had changed something in the project with an earlier command or edit, even only a document. Claude hears of that failure only from the agent's report
- a check that an agent left in the background, until that agent has read the end of its output file and it passed. It can read it in a later run too, once Claude has sent it a message. A notice that the run is over isn't enough. One that the shell's own `&` sends off counts only where a `wait` follows in the same command
- a check that ran through the tool `Monitor`, which answers before its command is done
- a check that was refused, never started, was interrupted or found no tests, as far as its output says so
- a run of pytest, unittest, Jest, Vitest, Mocha, `node --test`, RSpec or Minitest that skipped all its tests. With Jest, Vitest and `node --test`, one with only `todo` tests doesn't count either. With most other tools, such as `go test`, Cargo or Playwright, a run that skipped everything counts as passed
- a dry run, a syntax check such as `php -l`, or a command that only lists, prints or builds, as `./gradlew build -x test` does
- a format check, such as `prettier --check`
- a check script outside the project
- Claude reading the work over

When the agent that made the change runs the check, its exit code says whether it passed. Some commands hide that code: one with a pipe, as in `npm test | tail`, one where another command follows after `;` or `||`, and one with `--exit-zero`, `make -i` or `mvn -fn`. Behind `||`, as in `./setup || npm test`, the check may not have run at all. Nor may one inside an `if` or `case`, or in a loop over what a command or a variable gives. The same goes for one behind an `exit 0`, or behind a test whose failure the line hides, as in `[ -f Makefile ] && make test; true`. In all of these the output has to show the pass plainly, by a count of passed tests with no failure or by a line such as `All checks passed!`. A count such as `1 of 2 passed`, `3 passed, 4 total` with none skipped or `1 timed out`, a row that starts with `✗` and the help that `make` prints for a flag it doesn't know show none. Nor does the end of Node's summary where it names skipped or `todo` tests and `tail -5` has cut off how many passed. An empty one counts for a linter or type checker that says nothing when all is well, such as `eslint`, but not behind `tail -3` or a shorter end. `make`, `just`, `task` and `ninja` end a failed run with a line of their own, so there any output without a sign of trouble counts, even an empty one. That doesn't hold for `make -i`, nor where the check may not have run. An empty output never counts there. Neither of the two rules holds behind a filter, or where a `>` sends output to a file or to `/dev/null`.

Where the exit code is hidden, nothing counts behind `head`, behind a filter that doesn't look for failures too, or where two checks in one line both print a result. With several filters, one has to look for failures. Each other one has to as well, or only change the rows, as `sed 's/a/b/'` does. Where the output goes to a file, one command that shows the failures in it is enough, whatever others pick from it. All this also holds for a `head` or a filter behind a loop, brackets or `bash -c "..."`. A `tail` that several checks or the rounds of a loop share counts only where it plainly cut nothing off: `tail -30` with 5 rows does, and `tail -5` with 5 rows doesn't. So it is where they all wrote to one file or variable and the `tail` shows its end. `pytest && ruff check` hides none, so there the code decides. Where `tail -1` leaves one row to show the pass, it has to count the failures as well, or be pytest's last row, which names each failure.

None of this matters where the line prints the check's own exit code right after it, as in `npm test; echo exit=$?`. A 0 then counts, unless a failure shows or the check stands behind `||`. In a loop, each code that it prints has to be 0. With a flag such as `--exit-zero` it says nothing, so the output has to show the pass. In `! npm test; echo $?` it says that the check failed. After a pipe that code is in `${PIPESTATUS[0]}`, or in zsh in `${pipestatus[1]}`. When in doubt, Claude is asked for one more run.

A filter can still leave out what went wrong: with Node 22 or older, `node --test | grep -E "pass|fail"` shows no failure where Node cancelled one test and another passed, and that counts as passed. Nor does anything show that `xargs` had no file to hand to a linter, so that counts as passed too.

### Files changed by a shell command

They are found through Git. A file that you, your editor or another session changes while an agent's command runs counts as that agent's. With the mod, so can one that you deleted since that agent's last command. So can the files that differ once an agent checks out a bare commit or a remote branch, as with `git checkout origin/main`, or comes back from there. An agent that goes back to an earlier commit of its own after its check can bring the ask again too. These changes go unnoticed, so they bring no ask:

- any in a folder that is no Git working copy
- any outside the project, also those that an agent made with a file tool
- what a command changes after it went to the background, or while it runs through the tool `Monitor`
- code that a command changes after its own check passed, as in `pytest -q; sed -i … src/app.py`. Where the check fails, an ask comes if the command names the file
- files Git ignores, and build or install folders such as `node_modules` and `dist`
- a file that was copied with its old time, as by `cp -p`, or moved into the project
- a file that was deleted, moved or renamed before Git tracked it. Where mods are blocked, that goes for every file
- a file renamed only between upper and lower case, as `a.ts` to `A.ts`, on a disk that takes both for one name, as on macOS and Windows
- code that an agent's command puts back to a commit, as `git checkout`, `git restore`, `git stash` and `git reset --hard` do, where mods are blocked. With the mod, that goes unnoticed only where the agent undoes its own change, or where a script puts back what you changed in your editor since an agent's last command. A commit taken off a branch goes unnoticed in a worktree of the agent's own, and where a script switched to that branch itself. Nor does an ask come where one line takes a commit off a branch and then switches to a branch that still holds it. In a clone made with `--depth 1`, no ask comes either where a reset to what was just fetched takes off a commit of yours
- code that a `git merge`, a `git pull` or a change of branch brings in from older commits
- code in a Git submodule: no ask comes, and at most the folder is named
- with the mod, what an agent's command changed that was still under way as the session was killed, as by closing its window. All that was changed before brings the ask once you go on with that session, as with `--resume`
- with the mod, what is left once it has looked at 200 of the files Git lists as changed. It looks at code first
- a new file or folder whose name starts with a dot, such as `.coverage`, unless it is under `.github`
- with the mod, those in a folder that a `WorktreeCreate` hook of yours makes outside the project, unless it is a Git worktree of the same repository
- what a teammate in a terminal pane of its own changes, since that pane is a session of its own
- where mods are blocked, those in a worktree that the agent removed itself, unless it brought its work into the project first
- where mods are blocked, what an agent's command changed in a file that Claude edits too before that agent ends

Where mods are blocked, nothing that an agent changed before a `/clear`, or by a command that was under way then, brings an ask if the agent ends after it, however it changed the file.

## Role agents

The plugin brings five agents. Claude picks them when they fit, and you can name them:

| Agent | For | Model | Effort |
| :- | :- | :- | :- |
| `model-router:scout` | finding a file, a symbol or a setting | Haiku | `medium` |
| `model-router:verifier` | running tests, linters and builds | Haiku | `medium` |
| `model-router:implementer` | writing code to a settled plan | Sonnet | `medium` |
| `model-router:architect` | a design, or a cause nobody has found | Opus | left to Claude Code, [at most `high`](#effort) |
| `model-router:reviewer` | risky changes, and work no command can check | Opus | left to Claude Code, at most `high` |

None of them can start agents of its own. Your limits hold for them too.

## The skills an agent hears of

Claude Code gives each agent a list of all skills, and its own ones alone take about 6,500 characters. No agent finds that list in the prompt cache, so each one pays for it in full. The mod takes out the skills that Claude Code ships, such as `code-review`. Yours, your project's and your plugins' stay in it. The Skill tool tells an agent to use only names from the list. So take it that an agent uses none of Claude Code's own skills that it isn't shown.

What an agent is told decides what it is shown, by its brief, its own file and your `CLAUDE.md`:

- **A topic** keeps the skill for it. `claude-api` stays for words such as Claude, Opus, LLM or MCP, and `dataviz` for words such as chart, graph, dashboard or tooltip. Claude Code itself and the file `CLAUDE.md` don't count as Claude. The other skills whose text says when to use them stay in the same way, such as `run` for a screenshot of your app.
- **The word "skill"** keeps the whole list, and so does a name such as `/run`, `code-review` or its other name `/review`. A plain word such as "simplify" doesn't.

The same agents aren't shown the tool `ReportFindings`, which Claude Code's `code-review` skill hands its findings over with. An agent whose brief or file names that tool or `code-review` is, and so is every agent where your `CLAUDE.md` does. Where your organization [manages Claude Code](SECURITY.md#which-part-runs), the plugin doesn't see your `CLAUDE.md`, so there only the brief and the agent's file count.

The list also stays whole for:

- an agent whose file can't be found, or is longer than 24,000 bytes, since no more of it is read
- a teammate, a fork and the agent of a skill with `context: fork`
- a session with routing off, or where mods are blocked
- a session where your organization manages Claude Code, since Claude Code doesn't ask the plugin about the lists there

## Workflows, teams and forks

- **Workflow stages** are held to your rules and limits like any call. The router raises a stage's effort and never lowers it. `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` decides the model of each one, whatever its script names, unless a list closes that model. A project's settings can't set it.
- **Teammates** are routed as they start, and keep that model for all their tasks.
- **Forks** run on your session's model, or on that of the agent that started them. A skill with `context: fork` runs on the model the skill names, else on the one in the file of the agent it names, else on `CLAUDE_CODE_SUBAGENT_MODEL`, else like a fork. Your rules for agents reach neither, so name the model in the skill. Under a limit, the mod's step guard holds each request they make to it.

## Third-party providers

On a cloud provider, an alias can run an older version than on the Anthropic API:

- `haiku` runs Haiku 4.5 on Amazon Bedrock, Claude Platform on AWS, Google Cloud and Microsoft Foundry, and on a Claude apps gateway that offers it.
- On Bedrock in the EU and Asia Pacific, `sonnet` runs Sonnet 4.5 and `opus` runs Opus 5.5 until your account lists the 5.6 version under a regional prefix.

[Claude Code's table](https://code.claude.com/docs/en/model-config#model-aliases) has the current state. Haiku 4.5 and Sonnet 4.5 take no effort level, so the effort shown has no effect on them.

On the four cloud providers and on a Claude apps gateway, the guide doesn't name Haiku and Explore keeps your session's model, until the variable below names Haiku 5.5 or later, or `availableModels` opens Haiku only in such versions. A deployment's name that leaves out the version doesn't count. The router knows of a gateway only where your own or managed settings name it, with `forceLoginMethod` or `forceLoginGatewayUrl`. On any other it takes `haiku` for the newest. `model-router:scout` and `model-router:verifier` ask for `haiku` all the same.

To choose the version yourself, set the alias's variable in `~/.claude/settings.json`, to a model ID your account can use or, on Foundry, to your deployment's name:

```json
{
  "env": {
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "your-haiku-model-id",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "your-sonnet-model-id"
  }
}
```

Model Router follows it, and your limits go by the model it names. A name with a family's in it counts as that family, also by chance: `octopus-7b` counts as Opus. With several in it, it counts as the strongest of them, whatever you give it to. Your account may have one deployment for two families, such as Opus and Fable. If its name says neither, it is inside your limits where one of them is. The same name with `[1m]` at its end counts as another one. The setting applies to all of Claude Code. On Bedrock, Google Cloud's Agent Platform and Foundry, the Haiku one also moves background tasks, such as session titles, to Haiku.

In plan mode, a session on `opusplan` runs on Opus and one on `haiku` on Sonnet ([Claude Code's docs](https://code.claude.com/docs/en/model-config#opusplan-model-setting)). `/model-router`, the pane and the guide still take them for Sonnet and Haiku, since Claude Code says so. Limits and agents go by the model that really runs.

If your session's own model has a name that doesn't say its family, such as an inference profile's ARN, set `session_family` in your [override file](#override-files). Without it, Explore stays on your session's model, and a rule's `level` of `lookup` or `standard` counts only for an agent whose model is known. With `max_tier` or `min_tier` set, an agent that names no model runs on Opus or the nearest model inside them. With `session_family` it stays on your session's model where that is inside, if your own settings, your `ANTHROPIC_MODEL` or your `ANTHROPIC_DEFAULT_MODEL` name that model. Nothing tells Model Router of a `--model`, so one that only this flag names doesn't count. [Where mods are blocked](#where-mods-are-blocked), set `ANTHROPIC_DEFAULT_OPUS_MODEL` too: without it Claude Code runs `opus` on your session's own model there. So under a limit the router takes another one, unless `session_family` says that your session's model is inside. It also takes another one where only a project's `modelOverrides` names that model, since Claude Code may not have loaded that entry. Put the same entry in your own settings. `session_family` helps too, if you name that model as above, but not with the session set to plain `opus`. There only the entry helps, or an `ANTHROPIC_DEFAULT_OPUS_MODEL` of your own that holds the ARN or another such name, not a model's plain ID.

**Where mods are blocked, set `session_family` above all for such a name.** Without it, nothing stops an agent that runs on your session's own model, even if that model is outside your limits.

Some gateways have only names of their own, and answer a request for `claude-opus-5-6` with an error. An agent there fails when a call names `opus`, when a limit moves it to that model, or, with a limit set, when its own file names your session's model. So does Explore once `session_family` is set, and so do the plugin's own agents that ask for `haiku`. So tell Claude Code your gateway's name for each family, in `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL` and so on, as above.

## Organization allowlists

The router reads `availableModels`, `deniedModels`, `modelOverrides` and `maxEffortLevel`, and never picks a model they close. Where they leave nothing open that fits, the call goes on as Claude Code runs it. Under a limit it then runs on your session's model, if that is inside and neither the agent's file nor your `CLAUDE_CODE_SUBAGENT_MODEL` would put it on an open one. Else it is refused, except in two cases under `min_tier`. In both the strongest open model below it runs. Your own and managed lists may close every model from it up that `max_tier` allows. Or your own or managed `modelOverrides` and `ANTHROPIC_DEFAULT_*_MODEL` may run each of those below it. There an entry for any version of a model counts, since nothing tells which version runs. `/model-router` then says that the minimum can't be held. With no `max_tier`, the router goes above both `min_tier` and your session's model only where the call, or a rule, a file or a variable of your own, names a model that strong. The message names the models that are open and what to change.

Write a list of versions in the IDs your provider uses. On Amazon Bedrock they carry the prefix of your session's region, such as `us.anthropic.claude-opus-5-6`. On its Mantle endpoint they look like `anthropic.claude-opus-5-6`, and on every other provider like `claude-opus-5-6`. With an ID in another form, Claude Code runs an agent that asks for `opus` on your session's model. On Bedrock, Mantle, Foundry and Google Cloud's Agent Platform it does so too where your `ANTHROPIC_DEFAULT_OPUS_MODEL` names a version the list leaves out.

- On Bedrock and Mantle the mod sends the listed ID in its place in both cases, and on Foundry and Google Cloud's Agent Platform in the second. It doesn't send an entry with a major version alone, such as `claude-opus-5`, so write the minor version too, and the date where the ID has one.
- Nor does it send an ID that the provider wouldn't take: on Mantle one with a region's prefix, and on Bedrock one for another part of the world, such as `us.` for a session in Europe. The call is then left to Claude Code, and under a limit the family counts as closed.
- Where only your AWS profile names the region and the session started on a plain ID, the mod can't tell, and sends the listed ID whatever its prefix. Set `AWS_REGION` there.
- The settings hooks can send no ID, so under a limit they count that family as closed. On Bedrock they do the same where they can't tell the region.
- A deployment's name with a family's name in it, such as `my-opus`, turns the plain entry `opus` off. List the model's ID beside it, such as `claude-opus-5-6`, and give that ID the name in `modelOverrides`. Then `opus` runs your deployment, also after a new version comes out.

In your own settings an override can lead on to another one. Claude Code follows two of them for an alias and one for an ID, and your limits go by where that ends.

An organization can also stop the plugin's code from running. `allowManagedModsOnly`, an option of Claude Code's built-in guard under `pluginConfigs`, blocks its mod. [Where mods are blocked](#where-mods-are-blocked) says what runs then. A managed `disableAllHooks` stops its settings hooks as well, and so does `allowManagedHooksOnly` where managed settings don't turn the plugin on themselves. Then nothing routes, no limit holds, and nobody tells you. `claude plugin list` still says `enabled`, but `/plugin` shows `mod off` and gives the reason under its Errors tab.

### A project's model settings under a limit

With `max_tier` or `min_tier` set, a project's `availableModels`, `modelOverrides` and `ANTHROPIC_DEFAULT_*_MODEL` can take a model away from your agents, and never make a start certain. The router counts on such an entry only where it is a family's own name, such as `opus`, or a model's whole ID, such as `claude-opus-5-6`. Anything else in it could be any model: a deployment's name, `best`, `claude`, or an ID that another entry moves on. So with an `availableModels` of your own and a project that gives every family such a name, a skill that names one stops before its first request. Put the project's names in your own settings there, all of them at once: with only the one that a refusal names, every agent runs on that model.

An agent then runs on another model inside your limits. Where none is sure, it doesn't start, and the message names the file, or just the key `availableModels` where the project's list leaves nothing open. If the project's setting is right for you, put the same into your own `settings.json`: there it says which model a name stands for.

Nothing tells the router which versions your Claude Code knows, and one that it doesn't know opens no model. So [where mods are blocked](#where-mods-are-blocked), it doesn't count on a model that a project's list names by a version only. When you copy such a list, take only versions that `/model` shows. An unknown one in your own list turns that model off, and its agents run on your session's.

## Where mods are blocked

Model Router runs as a mod, which is plugin code inside Claude Code. An organization can allow only its own mods, with `allowManagedModsOnly` in managed settings. That is an option of Claude Code's built-in guard and stands under `pluginConfigs`, since it does nothing as a key of its own ([where it goes](https://code.claude.com/docs/en/plugins/mods/admin#stop-user-installed-mods-from-loading)). The plugin then works from settings hooks, which need Node.js 18 or later on your `PATH`. An administrator can also [install Model Router as the organization's own mod](https://code.claude.com/docs/en/plugins/mods/admin#install-your-organizations-mods).

| | Mod | Settings hooks with Node.js | Shell guard, without Node.js |
| :- | :- | :- | :- |
| Tells Claude which model fits which work | yes, under the list of agents | yes, in a note at the first prompt | no |
| Your rules, for each Agent call | yes | yes | no |
| Your limits, as an agent starts | yes | yes | yes, by refusing |
| Your limits, on agents already running | yes, at each request | from an agent's first tool call on, by stopping it ([some may stay](#with-nodejs)) | the same for `max_tier` |
| Redos and the check before a turn ends | yes | yes | no |
| [`agent_effort`](#effort) | yes | for an agent the main conversation starts on its own model | no |
| Workflow stages | yes | your limits only: a stage outside them stops, and some scripts are refused | `max_tier` only, by stopping |
| [Shorter lists of skills](#the-skills-an-agent-hears-of) for agents | yes, but not where your organization manages Claude Code | no | no |
| [What `max_tier` holds beside agents](#what-max_tier-holds-beside-agents) | yes | no, only notices | no |
| `/model-router`, status line, pane, [`session_routing`](#session-routing), [`prompt_effort`](#effort-for-each-prompt) | yes | no | no |

### With Node.js

At a session's first prompt, at most once a week, you see "Model Router runs from settings hooks here, since its mod isn't loaded". Where your organization allows the mod, look at the value of [`verify_gate`](#options). Options in `/config` and your override file work as usual, and `/model-router:route` still says what the router would do. If you also see "Model Router can't write to its data folder", redos and the check before a turn ends don't work until `~/.claude/plugins/data` takes files again.

**The guide** comes as a note at the first prompt of every session, after a compaction, and when you switch to a model that needs another one. After a `/rewind` to before that note, and in a `claude -p` session on Fable, it comes again with the second prompt.

**An agent that runs outside your limits is stopped before its first tool call there.** No hook hears of an agent's model before that. So its first request still goes out, and an agent that uses no tool runs to its end. The same goes for one that moves outside them while it runs. Claude reads which agent it was and why with its report, or for a teammate at your next prompt at the latest. Two kinds of agent aren't stopped: those that your own rule `route: false` leaves alone, and those on a model that your organization's managed settings force on agents. Your rule doesn't count for an agent whose file is a project's. Where mods are blocked, it doesn't count either once the search for that file takes too long. An agent under `min_tier` may stay too. It does where the lists close every model from `min_tier` up that `max_tier` allows, even if a model between its own and `min_tier` is open. It does too where you set or raised `min_tier` after Claude started it. A `max_tier` that you set or lower meanwhile stops it.

**Under a limit, more is refused at the start**, since a stopped agent has cost a request and its work isn't done. The message says what to change:

- A fork that Claude starts, unless your session's model is known to be inside. One you start yourself with `/subtask` runs on that model all the same. A skill with `context: fork`, unless its model is, also where managed settings force that model. Where the skill names an agent of a plugin that Claude Code may not have loaded, such as one in a project's `.claude/skills`, your session's model has to be inside too, or the skill names a `model`.
- A skill like that whose file names no model, as the first prompt of a `claude -p` or SDK run, or of a resumed session, unless Claude Code itself puts that session back on another model than your default. Nothing else names the session's model until Claude's first answer, so ask for the skill in words instead. In a new session in a terminal, and after `/clear`, it runs. One that starts in plan mode on Sonnet needs Opus inside your limits too at that point, since `opusplan` looks the same there. One on Haiku needs Sonnet inside them, since `haiku` runs on that in plan mode.
- A skill like that whose file names an alias, such as `fable`, which only an entry of your `modelOverrides` takes inside. An entry moves one version, and nothing here tells which one the alias runs. Name the ID in the skill's file instead, such as `claude-fable-5-2`.
- A skill of an MCP server with the name of an installed plugin. Give that server another name.
- An Agent call or a skill that only your project's `availableModels` or `modelOverrides` keep inside. Claude Code may not have loaded them, and nothing here tells: it drops a settings file for one wrong value, and `--setting-sources user` leaves a project's out. Put both keys in your own `~/.claude/settings.json` too.
- A workflow with a stage that plainly runs outside your limits. Its `agent()` names such a model, or under `max_tier` one that Model Router can't place, or names none where `CLAUDE_CODE_SUBAGENT_MODEL`, or else your session's own model, is outside. What counts is the model Claude Code would run for that name. Claude is told the lines and what they name, and leaves a saved workflow's file as it is. A run that is taken up again goes on.
- A message to an agent that would wake outside your limits, whether it was stopped or had ended. That holds for limits you set after its end too. Claude is told to start a new one. It can still ask a teammate to shut down. With a limit set, another agent's message to a fork is refused each time, since nothing tells which model the fork would wake on. Your conversation's own goes where its model is inside.
- One of Claude Code's own skills, such as `simplify`, when Claude calls it and a skill of that name here would start an agent outside your limits, though it doesn't replace Claude Code's own. Such is one below the start folder, or in a folder of another name. Type `/simplify` yourself and it runs.

**What the hooks can't see or hold:**

- A skill from `--plugin-dir` or `--add-dir` starts its agent on whatever model it names, for one request. [SECURITY.md](SECURITY.md#only-where-mods-are-blocked) lists the other gaps.
- An agent on your session's own model goes on, also outside your limits, where that model's name doesn't say its family. Set [`session_family`](#override-files), and it is held.
- An agent from `--agents` that shares its name with an agent file here runs on the model that file names. With no limit set, a file of your own counts only where it names a family, such as `sonnet`, and not a full ID.
- An agent named `Explore` from `--agents` or `--add-dir` is taken for the built-in one, which runs on Haiku. To keep its model, put it in a file in `~/.claude/agents`.
- An effort that the hooks write on a call holds as long as the agent lives, since Claude Code takes it for a chosen one. An agent held at `high` stays there after you lower the session with `/effort`, where Claude Code falls back to another model, and in a later turn whose skill sets an effort. It also hands that effort on to an agent it starts, on another model too, which would run at `medium` there. So an agent can run at more than it would without the hold, or at less.
- The effort of a rule's `level` stands for good too. The hooks write that level's, or a higher one that the agent might run at without it, up to `agent_effort`. They can't tell which version of a model runs, so a level saved for another version counts as well. An effort in a file that can't be read gives way to the level's.
- Claude Code also drops your own settings file for one wrong value, and the hooks notice only one in `availableModels`. Where a project sets a list too, an agent for which a call names a model that only your file opens then runs on your session's model, for one request also above `max_tier`.
- The check before a turn ends reads only the last 4 MiB of the conversation's transcript, so in a long session it can ask for a check that did run.
- An agent that merges its own branch after its check passed can bring the ask again.
- A `claude -p` run with a limit on turns or dollars gets no ask at all, since nothing here tells how much of it is used.
- A conversation forked with `--fork-session` starts without the first one's record: the runs a redo climbs from, the models you asked for and the unchecked work. Claude is also told again what a brief needs.

**In Claude Code's auto mode**, the hook sets an agent's model and effort after the call was reviewed. In some cases Claude Code then denies the call with "a hook changed this call's input after auto mode reviewed it", and Claude sends it again with both in place ([changed calls](https://code.claude.com/docs/en/hooks#pretooluse-updatedinput-in-auto-mode)). In a session above `high` this goes for each agent whose effort the hook holds. A call that names a model inside your limits and an effort goes out as it is.

### Without Node.js

At a session's first prompt you see "Model Router is off in this session", with the reason. With a Node.js older than 18 it says that the check failed. Nothing is routed. If you set `max_tier` or `min_tier`, the shell guard still holds them:

- An agent starts only when its call names `haiku`, `sonnet`, `opus` or `fable` inside your limits. Claude is told which names work.
- A fork that Claude starts is refused unless your session's model is inside them. A skill or a command of yours runs only where its file shows in plain lines that it starts no agent. So one with `context: fork` is always refused, and so is one of a plugin from a folder on your machine, or of one whose name another plugin has. Claude can't call Claude Code's own skills either, such as `simplify`. Type `/simplify` yourself and it runs, as all but `/code-review` and `/review` do.
- An agent is also refused where a setting could move that name to another model, such as `modelOverrides`, or a project's `ANTHROPIC_DEFAULT_*_MODEL` variable with a name of its own. In such a variable of yours any name is fine, unless it says a family outside your limits.
- An agent that runs above `max_tier` all the same, such as a workflow stage, is stopped before its first tool call there. One under `min_tier` isn't, since nothing here tells whether a stronger model is open to it. Nor is one on the model that `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` names, or `CLAUDE_CODE_SUBAGENT_MODEL` with its `FORCE` variable on, unless a project's settings name or force it.

Install Node.js 18 or later to get routing back. `node --version` shows whether your shell finds it. With asdf, mise, nodenv or Volta the hooks take the version you set for all projects. Where you set none, or an older one than 18, they take the project's own.

With Node.js in place, the shell guard also answers for a single hook that fails or takes longer than 6 seconds, as you send a prompt or type a command, or as Claude starts an agent or a skill. At an agent's tool call it answers from the second such failure in a row, and the first lets the agent go on. Calls that an agent makes side by side count as one failure. It knows less than the router, so it can then stop an agent that the router had let out of `max_tier` on purpose. For a workflow or a message to an agent nothing answers. The agents it starts or wakes are held at their own tool calls.

## What max_tier holds beside agents

With the mod, `max_tier` also holds these. `min_tier` holds only the last.

- **A web search of an agent.** While one runs, a search of your main conversation runs on that model too. Where your lists of models leave none open inside the limit, it runs on the agent's own model, or not at all where that is above. One that would run above the limit doesn't run either where your organization's settings or another plugin keep the router from giving it a model.
- **A hook of type `agent` or `prompt`** that settings give a stronger `model`, whether yours or a project's. A hook of type `agent` is an agent, so your own is held as well. One of type `prompt` needs a model's full ID inside your limit: your session's own, one that your settings name, or that of a model an agent has run on. Until there is one, the hook stays as it is, and you get a notice. Where a project's settings file has too much in it for the router to work through, no hook that names a model runs.
- **A project's advisor** (`advisorModel`). It doesn't run, and you get a notice. Your own advisor stays, also above `max_tier` and where the project names the same model, since you chose it. In a terminal Claude Code has taken the project's advisor by the time the router is asked, so there the advisor is off for that session. It stays off when the project's file stops naming one, since Claude Code would go on with it. To consult it, name the same model in your own `~/.claude/settings.json` and start Claude Code again. To consult another, name that as you start, with `--settings` and not `--advisor`: `claude --settings '{"advisorModel": "opus"}'`. Claude Code itself ends the advisor on January 5, 2027, or [for some accounts](https://code.claude.com/docs/en/advisor) on January 20, unless `CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR` is `1` in your shell or your own settings.
- **The few words on what an agent is at**, such as "Running the tests". In a terminal and in some apps Claude Code asks for them about every 30 seconds, on the agent's own model. While an agent runs whose own model is above `max_tier`, such as a fork of an Opus session under `sonnet`, they are off for every agent. The agents work on without them, and the lists show each one's description instead.
- **A teammate in a terminal pane of its own**, with its web searches. A stronger model that you pick with `/model` in that pane is lowered too. The pane still names the model you picked. `min_tier` raises a weaker one, and its searches only with `max_tier` set too.

`/model-router off` ends all of this at once, except for hooks and, outside a terminal, a project's advisor. Those come back when a settings file changes or you start Claude Code again, and the command or the pane's button says so. After a `/clear`, which drops the switch, a line says where your limit holds them only later.

The router turns the advisor off with the variable `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` in a terminal, and where your organization [manages Claude Code](SECURITY.md#which-part-runs). Each command that Claude Code runs meanwhile inherits it. So a `claude` that you or an agent start from there has no advisor at first. Turn it on there with `/advisor`, which needs the router in that session too, or start it with `env -u CLAUDE_CODE_DISABLE_ADVISOR_TOOL claude`. One that starts while an agent searches the web keeps that search's model for its own searches. And one that starts while the few words are off has none for its own agents, unless the router runs there too.

Not held:

- A hook that another plugin, a skill or an agent's file brings. One of type `agent` brings a notice once it has run. One of type `prompt` brings one only from a skill, as the skill loads, and none where your organization [manages Claude Code](SECURITY.md#which-part-runs).
- Any hook where your organization manages Claude Code. You get a notice of a project's.
- The request that reads a web page for an agent's `WebFetch`, and those that check calls in Claude Code's auto mode. A project's settings can name a stronger model for them. [You get a notice](SECURITY.md#on-every-path) of one above `max_tier`.
- All of this [where mods are blocked](#where-mods-are-blocked). You get a notice of what a project's settings name, and of a hook of type `agent` once it has run.

## What it can't do

- It doesn't hold your session itself to your limits, also not one started with `claude --agent`. When a project's settings name a model for your session above `max_tier`, you get a notice that names the file. When they move the model you picked, with a list or an override, you get none. [SECURITY.md](SECURITY.md#known-ways-past-a-limit) has every known way past a limit.
- It doesn't try a failed call again, and doesn't rest an overloaded model. Set `fallbackModel` in Claude Code for that.
- It never changes which agent runs and never approves a tool call. If another plugin's hook rewrites the same Agent call, Claude Code doesn't say which one wins.
- It doesn't run under `claude --bare`, which starts no plugin hooks or mods.
- It doesn't watch usage credits. On a plan where Fable bills to them, an agent on Fable can stop at Claude Code's consent prompt, and `claude -p` bills without asking. `max_tier` at `opus` keeps agents off Fable.
- It hasn't run on a real account of Amazon Bedrock, Google Cloud or Microsoft Foundry yet. The [tests](TESTING.md) cover them with stand-ins. Its pane was tried on macOS in the real desktop app and VS Code extension, with a local program in place of the model, and in neither on Windows or Linux.

What it stores, and where, is in [SECURITY.md](SECURITY.md#what-it-stores).
