# Model Router

A Claude Code plugin that sets the model and effort of each agent Claude starts, keeps them inside your limits, and pushes long work to agents. It is an independent project, not made or endorsed by Anthropic.

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

**What it needs.** Claude Code 2.1.354 or later, and `sh` on your `PATH`, which Git for Windows brings on Windows. Where your organization blocks mods, it also needs Node.js 18 or later on your `PATH`. Without Node.js there, it routes nothing and only holds `max_tier` and `min_tier`. Model Router supports Claude Code 2.1.355 and 2.1.354, the two newest releases when this version's checks began.

**What you set.** In `/config`, with the default in brackets: `routing_mode` (`auto`), `max_tier` (`none`), `min_tier` (`none`), `verify_gate` (`true`), `session_check` (`ask`), `delegation` (`strict`) and `session_family` (`none`). Under `strict`, Claude's own tool calls are refused after a lot of work in one turn, until it starts an agent. Set `delegation` to `on` or `off` to stop that.

**What you type.** `/model-router` shows how routing stands, and `/model-router help` lists the rest: on and off, the pane, usage, models and a dry run of one call. `/model-router:route` asks Claude which model fits a task.

**What it runs.** The mod in `hooks/router.ts`, inside Claude Code. The settings hooks in `hooks/hooks.json` start `sh`, and end at once where the mod runs. Where it doesn't, they start `scripts/router.mjs` with Node.js, or `scripts/guard.sh` without it. When you pick a setup in the question at a session's start, the mod runs Claude Code's `/model` and `/effort`. It writes one option, `session_check`, when you ask it to.

**What it keeps.** Counts, models, token and cost figures, the names of changed files, and each agent call's short description, which a redo is found by. No prompt and no brief. It opens no network connection of its own.

`evals/` holds the cases that `claude plugin eval` runs, and `tsconfig.json` is for an editor. `classic/` is the source of `scripts/router.mjs`. None of them runs in a session.

The [guide](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md) covers every setting and what to do about a surprise. Apache-2.0.
