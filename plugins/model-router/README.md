# Model Router

A Claude Code plugin that tells Claude which model fits which work, keeps each agent inside your limits, and shows what ran and why. It doesn't make Claude start agents. It is an independent project, not made or endorsed by Anthropic.

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

That is for a terminal or VS Code. The [guide](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md#install-update-and-uninstall) says how to install it in the desktop app.

**What it needs.** Claude Code 2.1.355 or later, and `sh` on your `PATH`. Git for Windows brings it on Windows, but its recommended setup leaves `C:\Program Files\Git\bin` off the `PATH`. Where your organization blocks mods (plugin code that runs inside Claude Code), it also needs Node.js 18 or later on your `PATH`. Without Node.js there, it routes nothing and only holds `max_tier` and `min_tier`. Model Router supports the newest Claude Code of each app: 2.1.358 in the terminal and VS Code, and 2.1.355 in the desktop app, when this version's checks began.

**What you set.** In `/config`, or [where VS Code and the desktop app keep it](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md#configuration), with the default in brackets: `routing_mode` (`auto`), `max_tier` (`none`), `min_tier` (`none`), `agent_effort` (`high`), `verify_gate` (`true`), `session_check` (`off`), `delegation` (`off`), `session_routing` (`off`) and `session_family` (`none`). With `delegation` at `on`, Claude is told once, on long work, what agents are good for. With `session_routing` at `auto`, a prototype, a small request to Sonnet sorts your prompts until your own conversation is on your session's model. Till then it runs on a cheaper one where that suits the work.

**What you type.** `/model-router` shows how routing stands, and `/model-router help` lists the rest: on and off, the pane, usage, models, a dry run of one call, the rules that count here and the session check. `/model-router:route` asks Claude which model fits a task.

**What it adds.** Five agents: `model-router:scout` and `model-router:verifier` on Haiku, `model-router:implementer` on Sonnet, and `model-router:architect` and `model-router:reviewer` on Opus. Claude reads their descriptions in each session, and the guide for choosing a model.

**What it runs.** The mod in `hooks/router.ts`. The settings hooks in `hooks/hooks.json`, commands that Claude Code runs at set moments, start `sh`. One of them comes before every tool call. Where the mod runs, they end at once, but for two. The one at a session's start comes before the mod is up, and notes the session where Node.js is there. With `max_tier` set, one more can tell you, once in a session, that a hook of type `agent` ran on a stronger model. Where the mod doesn't run, they start `scripts/router.mjs` with Node.js, or `scripts/guard.sh` without it. With `session_check` at `ask`, a new session on a model or effort too low for planning brings a question, and when you pick a setup there, the mod runs Claude Code's `/model` and `/effort`. It writes one option, `session_check`, when you ask it to.

**What it keeps.** Counts, models, token and cost figures, the names of changed files, and each agent call's short description, by which a second try finds the run it repeats. Where mods are blocked, also the command of a check that an agent left running in the background. No prompt, and no brief, which is what Claude writes to an agent. It opens no network connection of its own. [SECURITY.md](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/SECURITY.md) lists each file it writes and each program it starts.

`evals/` holds the cases that `claude plugin eval` runs, and `tsconfig.json` is for an editor. `classic/` is the source of `scripts/router.mjs`. None of them runs in a session.

The [guide](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md) covers every setting and what to do about a surprise. Apache-2.0.
