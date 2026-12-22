# Model Router

A plugin for Claude Code that makes the main session hand work to agents and keeps each agent's model and effort within the limits you set. It is an independent project, not made or endorsed by Anthropic.

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

Requirements: Claude Code 2.1.351 or later, `sh` and Python 3.9 or later as `python3` or `python`, all on your `PATH`. On Windows `sh` comes with Git for Windows. With no Python, a call that starts an agent or a skill is refused while `max_tier` or `min_tier` is set. The launcher reads that from the variables and from a file Python keeps from your own options, since a project's settings `env` can set the variables. Where the two disagree it refuses, with a line that says how to fix it. Before that file exists, a project that names a Model Router option in its settings gets the call refused under any value. The same check decides whether a check gets the 6-second deadline. Model Router supports Claude Code 2.1.352 and 2.1.351, the two newest releases when this version's checks began. This version's automated checks also pass on 2.1.354, which brought Opus 5.6 and Sonnet 5.6. Check yours with `claude --version`. The native installer's default channel serves the newest release. npm's `latest` tag and the `stable` channel can lag behind it, so with npm install `@anthropic-ai/claude-code@next`.

Options, in `/config`: `routing_mode` (`auto`), `max_tier` (`none`), `min_tier` (`none`), `verify_gate` (`true`), `session_check` (`ask`), `delegation` (`strict`) and `session_family` (`none`). Commands: `/model-router`, `/model-router:route`, `/model-router:models` and `/model-router:usage`.

What it runs: the hooks in `hooks/hooks.json` and the mod `hooks/router.ts`, which start `sh` and Python on your machine. For a setup you pick when a session starts below the recommended ones, the mod also runs Claude Code's `/model` and `/effort`. It writes one option, `session_check`, when you ask it to. What it keeps: a ledger and state files in the plugin's data folder, private to your user on macOS and Linux, never a prompt, brief or description. On a Python that writes no bytecode, such as the macOS system Python, it caches compiled code in `~/.cache/model-router/pycache`. When you close the routing pane, Claude Code keeps one key for the mod, `view-closed`, in its own store for the plugin, and opening the pane with `/model-router view` clears it. It makes no network call of its own. On macOS and Linux it reads the environment of the Claude Code process, by variable name and never printing a value, to see a model or effort variable your shell set that a project's settings replaced.

`evals/` holds the cases `claude plugin eval` runs; `tsconfig.json` points an editor at the types Claude Code writes into `.claude-plugin/types/`. Neither runs in a session.

How it decides, its options and its limits are in the [main README](https://github.com/crisnahine/claude-code-model-router#readme). Apache-2.0.
