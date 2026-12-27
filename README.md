# Model Router

Model Router is a Claude Code plugin. When Claude starts an agent, it helps Claude choose a model that fits the work, holds that choice to limits you set, and shows you what ran and why.

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badge-version.svg" height="28" alt="version 0.3.2"></a>
  <a href="#requirements"><img src="docs/assets/badge-claude-code.svg" height="28" alt="Claude Code 2.1.355 or later"></a>
  <a href="#requirements"><img src="docs/assets/badge-node.svg" height="28" alt="Node.js 18 or later, only where mods are blocked"></a>
  <a href="CONTRIBUTING.md"><img src="docs/assets/badge-dependencies.svg" height="28" alt="dependencies: none"></a>
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" height="28" alt="license: Apache-2.0"></a>
  <a href="https://discord.gg/6rmDEdFKr"><img src="docs/assets/badge-discord.svg" height="28" alt="Discord: join the chat"></a>
</p>

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

That is for a terminal or VS Code. The guide says how to [install it in the desktop app](docs/GUIDE.md#install-update-and-uninstall). It works as installed. Check the [requirements](#requirements): it needs a current Claude Code.

## Is it for you?

An agent is a helper Claude starts for a part of the work: a subagent, a teammate in an agent team, or a stage of a workflow. When nothing names a model for one, it runs on your session's own. So in an Opus session, a plain file search runs on Opus too.

**It helps if**

- Claude starts agents in your sessions: at your request, or from skills, workflows and agent teams.
- You work on Opus or Fable and don't want either for every search and test run.
- You want a firm limit, such as no agent above Sonnet, or none on Haiku.
- You want to see which agent ran on which model, and what it cost.

**You don't need it if**

- Claude rarely starts an agent for you. The plugin doesn't start any either.
- You want every agent on one model. Claude Code [does that by itself](https://code.claude.com/docs/en/sub-agents#run-every-subagent-on-one-model).
- You want another model for your main conversation, or models that aren't Claude's. For the first, type `/model sonnet`. An option that picks between Claude models for you, [`session_routing`](docs/GUIDE.md#session-routing), is a prototype and off by default.

## What it does

- **Claude picks, by a short guide.** The plugin adds the guide to the tool Claude starts agents with. Haiku finds single things and runs checks. Sonnet makes complete lists, applies written rules, answers from given files and writes to a clear brief (the task as Claude words it for the agent). Everything else stays on your session's model, or in a Fable session goes to Opus.
- **Your limits hold.** You set the strongest and the weakest model an agent may use, and the plugin holds each agent to them as it starts and while it runs.
- **A second try gets more.** When Claude sends failed work out again, the new run goes to your session's model, in a Fable session to Opus first. If it was there already, it gets more effort, or a stronger model that your `max_tier` allows.
- **Agents don't take over your highest effort.** In a session at `xhigh` or `max`, a subagent nobody chose an effort for runs at `high`, and so does one on a model you saved a higher level for. `agent_effort` changes that. [Forks, teammates and workflow stages](docs/GUIDE.md#effort) keep theirs.
- **Agents' code gets a check.** When an agent changed code and no check has run on it since, Claude is asked once to run the project's own.
- **Five agents come with it.** `scout` and `verifier` run on Haiku, `implementer` on Sonnet, and `architect` and `reviewer` on Opus. Claude picks one when it fits, and [you can name them](docs/GUIDE.md#role-agents).

## What you see

A pane beside the chat, or above the prompt in a narrow window or Claude Code's classic renderer, draws the models as a ladder, with a mark for each agent on the one it runs on. It opens by itself in a terminal of [144 columns or more](docs/GUIDE.md#the-routing-pane). The figures here are made up:

```text
▁▃▅▇ Model Router                                          routing on
This session: ▅ Opus 5.6, medium effort

▇ Fable   ────────────────────────────────────────────────
▅ Opus    ───┬───────✓────────────────────────────────────  1  $0.412
▃ Sonnet  ───│───✓────────────────────────────────────────  1  $0.061
▁ Haiku   ───✓────────────────────────────────────────────  1  $0.004

3 done                                                    $0.477 est.

✓ review the retry design                            4m 23s    $0.412
  ▅ Opus 5.6 · its conversation's model · medium effort

✓ fix the flaky webhook test                         1m 37s    $0.061
  ▃ Sonnet 5.6 · Claude picked it · medium effort

✓ find the webhook endpoint                             21s    $0.004
  ▁ Haiku 5.5 · from Opus: it only finds and reads · medium effort

Costs are Claude Code's own estimates.

[ turn routing off ]   [ close ]   Ctrl+X, then Tab to a button
```

A line under each agent call says the same in short, and one at the prompt counts the agents and what they cost. The desktop app and VS Code show it all as cards and buttons. Claude reads none of it, so it costs no tokens. The guide says [what each part means](docs/GUIDE.md#in-a-session).

## Requirements

- Claude Code 2.1.355 or later. In a terminal, `claude --version` shows yours and `claude update` updates it. On the `stable` channel, or with Homebrew, WinGet, apt, dnf or apk, [it takes another step](docs/FAQ.md#what-happens-on-an-older-claude-code). The desktop app has a copy of its own: type `/status` in the Code tab and read the Claude Code row, and update the app if it is older. The VS Code panel has its own copy too, with the version number of the extension: update the extension if it is older.
- `sh` on your `PATH`. macOS and Linux have it. On Windows, Git for Windows brings it, and [one more step](docs/GUIDE.md#install-update-and-uninstall) may be needed.
- Node.js 18 or later, only where your organization blocks mods (plugin code that runs inside Claude Code). [Less works there](docs/GUIDE.md#where-mods-are-blocked). Your limits hold as an agent starts, and one that runs outside them all the same is stopped at its next tool call. There is no pane and no `/model-router`.

Model Router supports the newest Claude Code of each app: 2.1.358 in the terminal, VS Code and the desktop app, when this version's checks began.

## Change something

| To | Do this |
| :- | :- |
| Keep agents off costly models | Set `max_tier` in `/config`, for example to `sonnet` |
| Keep agents off Haiku | Set `min_tier` to `sonnet` |
| Pick the model for one piece of work | Say so in your prompt: "Use opus for the review." |
| Fix one agent's model for good | Add `{"agents": {"code-reviewer": {"model": "opus"}}}` to `~/.claude/model-router.json` |
| Ask what a call would run on, and why | `/model-router explain --agent code-reviewer` |
| See what agents ran on and cost in the last 7 days | `/model-router usage` |
| Turn routing off for this session | `/model-router off` |

VS Code and the desktop app keep the options [in another place](docs/GUIDE.md#configuration). The guide has [every option](docs/GUIDE.md#options), [every command](docs/GUIDE.md#commands) and [what to do about a surprise](docs/GUIDE.md#fix-a-surprise).

## Benchmark

This is about one option, [`session_routing`](docs/GUIDE.md#session-routing), a prototype that is **off by default**. It picks your own conversation's model by the work you ask for. We ran 40 single requests, 6 times each, in three kinds of session:

| Session | Mean cost of a task | All tasks, in dollars | Solved |
| :- | :- | :- | :- |
| Opus 5.6 alone | - | - | 237 of 240 |
| Opus 5.6 with the option | 22% less (95% range 14% to 29%) | 14% less | 233 of 240 |
| Sonnet 5.6 | 47% less (45% to 49%) | 46% less | 234 of 240 |

By a rule fixed first, the option won against Opus alone. It saved only where it picked Sonnet, so nothing on larger faults, nor on reviews, which all stayed on Opus then. Sessions more than an hour apart save less, and long conversations weren't measured.

**Why not just use Sonnet?** On these tasks that was cheaper. A plain Sonnet 5.6 session did the same tasks for 0.53 times the cost of the Opus session (95% range 0.51 to 0.55) and solved 234 of 240 runs. Against that Sonnet session the work cost 1.48 times as much with Model Router (95% range 1.35 to 1.63). The option is for an Opus session with a mix of small and hard requests that you don't want to sort by hand.

Without it we claim no saving. Read [the benchmark of 0.3.2](docs/BENCHMARK_0.3.2.md) before you quote this.

[The strategy](docs/STRATEGY.md) says why this design won, what was dropped, and what may not change without a new won round.

## What it doesn't do

- Claude makes the choice, and it can choose badly. The plugin doesn't read the brief to correct it.
- It doesn't try a failed call again, and it doesn't step in when a model is overloaded. For that, set `fallbackModel` in Claude Code.
- A repository's settings can turn the plugin off, and nothing in the plugin can see that. They can also choose the model of your main conversation's web searches, which `max_tier` doesn't hold. [SECURITY.md](docs/SECURITY.md#what-a-repository-can-do) says what else they can do, and lists [every known way past a limit](docs/SECURITY.md#known-ways-past-a-limit).

It opens no network connection of its own, and stores no prompt and no brief. What it keeps stays on your machine: [counts, models, costs, names of changed files and each agent call's short description](docs/SECURITY.md#what-it-stores). Where mods are blocked, it also keeps the command of a check that an agent left running.

## More

[Guide](docs/GUIDE.md) · [Questions](docs/FAQ.md) · [Security](docs/SECURITY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Every page](docs/README.md)

Found a bug? Open a [GitHub issue](https://github.com/crisnahine/claude-code-model-router/issues), or ask on [Discord](https://discord.gg/6rmDEdFKr).

Apache-2.0, see [LICENSE](LICENSE). Copyright 2026 Cris Nahine. An independent project, not made or endorsed by Anthropic.
