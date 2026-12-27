# Model Router

**Opus for the hard work. Sonnet for the rest. No typing `/model` all day.**

With the option `session_routing` on, this free Claude Code plugin sorts what you ask for in an Opus session. Ordinary requests run on Sonnet, which costs half as much per token, and hard work stays on Opus.

**It won [our benchmark](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/BENCHMARK_0.3.2.md) against <!--f opus-->Opus 5.6<!--/f--> alone.** A task cost <!--f saved-->22% less<!--/f--> on average, and all <!--f tasks-->40<!--/f--> tasks together <!--f saved_all-->14% less<!--/f-->. It solved <!--f solved-->233 of 240<!--/f--> runs, and Opus alone <!--f solved_opus-->237<!--/f-->. Plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->47% less<!--/f--> and solved <!--f solved_sonnet-->234<!--/f-->, so if it is good enough for all your work, type `/model sonnet`. Model Router is for a mix, where hard work should get Opus without you choosing each time.

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

**Then turn the saving on** in `/config`: set `session_routing` to `auto` if you never chose a model, or `always` if one is saved in your settings. It's a prototype, off until then, and starts with your next conversation. The install command is for a terminal or VS Code. The [guide](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md#install-update-and-uninstall) says how to install it in the desktop app.

**What it needs.** Claude Code 2.1.355 or later, and `sh` on your `PATH`. Git for Windows brings it on Windows, but its recommended setup leaves `C:\Program Files\Git\bin` off the `PATH`. Where your organization blocks mods (plugin code that runs inside Claude Code), it also needs Node.js 18 or later on your `PATH`. Without Node.js there, it routes nothing and only holds `max_tier` and `min_tier`. Model Router supports the newest Claude Code of each app: 2.1.358 in the terminal, VS Code and the desktop app, when this version's checks began.

**What it does for agents, as installed.** It tells Claude which model fits which work, keeps each agent inside your limits, and shows what ran and why. It doesn't make Claude start agents. In an Opus session we claim no saving for this part. In a <!--f fable-->Fable 5.2<!--/f--> session work with agents cost <!--f fable_medium-->44% less<!--/f--> at `medium` effort (95% range <!--f fable_medium_range-->34% to 52%<!--/f-->), and <!--f fable_xhigh-->70% less<!--/f--> at `xhigh` (<!--f fable_xhigh_range-->63% to 75%<!--/f-->), with version <!--f fable_version-->0.3.1<!--/f--> on <!--f fable_tasks-->20<!--/f--> tasks. With Model Router at `xhigh` the work cost <!--f fable_cross-->1.01 times<!--/f--> as much as without it at `medium` (95% range <!--f fable_cross_range-->0.85 to 1.21<!--/f-->). A plain <!--f opus-->Opus 5.6<!--/f--> session solved the same tasks for less ([read this first](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/BENCHMARK_0.3.1_FABLE.md#before-you-quote-this)).

**What you set.** In `/config`, or [where VS Code and the desktop app keep it](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md#configuration), with the default in brackets: `routing_mode` (`auto`), `max_tier` (`none`), `min_tier` (`none`), `agent_effort` (`high`), `verify_gate` (`true`), `session_check` (`off`), `delegation` (`off`), `session_routing` (`off`) and `session_family` (`none`). With `delegation` at `on`, Claude is told once, on long work, what agents are good for. With `session_routing` on, a short request to Sonnet sorts your prompts until your own conversation is on your session's model. Till then it runs on a cheaper one where that suits the work.

**What you type.** `/model-router` shows how routing stands, and `/model-router help` lists the rest: on and off, the pane, usage, models, a dry run of one call, the rules that count here and the session check. `/model-router:route` asks Claude which model fits a task.

**What it adds.** Five agents: `model-router:scout` and `model-router:verifier` on Haiku, `model-router:implementer` on Sonnet, and `model-router:architect` and `model-router:reviewer` on Opus. Claude reads their descriptions in each session, and the guide for choosing a model.

**What it runs.** The mod in `hooks/router.ts`. The settings hooks in `hooks/hooks.json`, commands that Claude Code runs at set moments, start `sh`. One of them comes before every tool call. Where the mod runs, they end at once, but for two. The one at a session's start comes before the mod is up, and notes the session where Node.js is there. With `max_tier` set, one more can tell you, once in a session, that a hook of type `agent` ran on a stronger model. Where the mod doesn't run, they start `scripts/router.mjs` with Node.js, or `scripts/guard.sh` without it. With `session_check` at `ask`, a new session on a model or effort too low for planning brings a question, and when you pick a setup there, the mod runs Claude Code's `/model` and `/effort`. It writes one option, `session_check`, when you ask it to.

**What it keeps.** Counts, models, token and cost figures, the names of changed files, and each agent call's short description, by which a second try finds the run it repeats. Where mods are blocked, also the command of a check that an agent left running in the background. No prompt, and no brief, which is what Claude writes to an agent. It opens no network connection of its own. [SECURITY.md](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/SECURITY.md) lists each file it writes and each program it starts.

`evals/` holds the cases that `claude plugin eval` runs, and `tsconfig.json` is for an editor. `classic/` is the source of `scripts/router.mjs`. None of them runs in a session.

The [guide](https://github.com/crisnahine/claude-code-model-router/blob/main/docs/GUIDE.md) covers every setting and what to do about a surprise. Apache-2.0. An independent project, not made or endorsed by Anthropic.
