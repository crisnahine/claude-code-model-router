# Model Router

A Claude Code plugin that runs each agent on the model its work needs, inside the limits you set.

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badge-version.svg" height="28" alt="version 0.3.0"></a>
  <a href="#requirements"><img src="docs/assets/badge-claude-code.svg" height="28" alt="Claude Code 2.1.356 or later"></a>
  <a href="#requirements"><img src="docs/assets/badge-node.svg" height="28" alt="Node.js 18 or later, only where mods are blocked"></a>
  <a href="CONTRIBUTING.md"><img src="docs/assets/badge-dependencies.svg" height="28" alt="dependencies: none"></a>
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" height="28" alt="license: Apache-2.0"></a>
  <a href="https://discord.gg/6rmDEdFKr"><img src="docs/assets/badge-discord.svg" height="28" alt="Discord: join the chat"></a>
</p>

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

- **Each agent gets a fitting model.** Haiku finds and reads, Sonnet writes and fixes, Opus takes the judgment calls. Claude picks from that table, and the router fills in what a call leaves out.
- **Your limits hold.** Set the strongest and the weakest model an agent may use. The router checks every agent as it starts and each request it makes.
- **Long work goes to agents.** When Claude does a lot itself in one turn, it is told to hand the work over, and its next tool call waits until it does. You can turn that down or off.
- **Weak results climb.** A failed piece of work runs again one step higher: more effort first, then the next model up.
- **Nothing ends unchecked.** When an agent changed files and no test ran after it, Claude is asked once to run one.
- **New models need no update.** The router asks for `haiku`, `sonnet`, `opus` or `fable`, and Claude Code picks the version.

Model Router is an independent project, not made or endorsed by Anthropic.

## See it work

A pane beside the chat draws the models as a ladder, with a mark for each agent on the one it runs on:

```text
▁▃▅▇ Model Router                                       routing on
This session: ▅ Opus 5.6, medium effort

▇ Fable   ─────────────────────────────────────────────
▅ Opus    ───────────┬─────────────────────────────────
▃ Sonnet  ───────✓───✓─────────────────────────────────  2  $0.079
▁ Haiku   ───✓─────────────────────────────────────────  1  $0.002

3 done                                                 $0.081 est.

✓ check the exports                                   7s    $0.040
  ▃ Sonnet 5.6 · from Opus: everyday work · medium effort

✓ count the TODO comments                             7s    $0.040
  ▃ Sonnet 5.6 · Claude picked it · medium effort

✓ find the source files                               7s    $0.002
  ▁ Haiku 5.5 · finding and reading · medium effort

Claude's own work  ━━━━━━━─────────  46% of the hand-off limit
Costs are Claude Code's own estimates.

o: turn routing off   x: close
```

The desktop app, VS Code and the phone show the same as cards and buttons. Claude reads none of it, so it costs no tokens. The guide says [what each part means](docs/GUIDE.md#in-a-session).

## Requirements

- Claude Code 2.1.356 or later. `claude --version` shows yours.
- `sh` on your `PATH`. macOS and Linux have it, and Git for Windows brings it.
- Node.js 18 or later, only where your organization blocks mods.

Model Router supports Claude Code 2.1.357 and 2.1.356, the two newest releases when this version's checks began.

**Where mods are blocked**, the same router runs from settings hooks with Node.js. It still picks models, holds limits as an agent starts, and asks for checks. The pane, `/model-router`, the hand-off to agents and workflow routing need the mod. Without Node.js there, nothing is routed, and only your limits hold. The guide has [the full comparison](docs/GUIDE.md#where-mods-are-blocked).

## Set it up

It works with no setting changed. To change something, open `/config`:

| Option | Default | What it does |
| :- | :- | :- |
| `max_tier` | `none` | The strongest model an agent may run on: `haiku`, `sonnet`, `opus` or `fable` |
| `min_tier` | `none` | The weakest one: `sonnet`, `opus` or `fable` |
| `delegation` | `strict` | `on` advises Claude to use agents and refuses nothing. `off` leaves it alone |
| `verify_gate` | `true` | `false` skips the check before a turn ends |
| `session_check` | `ask` | `off` stops the question when a session starts below a good setup for planning |
| `routing_mode` | `auto` | `off` leaves every call as it is, and your limits stop too |
| `session_family` | `none` | Your session's model family, where a gateway's name hides it |

To fix one agent's model, add it to `~/.claude/model-router.json`:

```json
{"agents": {"code-reviewer": {"model": "opus"}}}
```

For one piece of work, write a sentence that starts with "use", such as "Use opus for the review." The guide lists [every setting by task](docs/GUIDE.md#configuration) and says [what to do about a surprise](docs/GUIDE.md#fix-a-surprise).

## Commands

| Command | What it shows or does |
| :- | :- |
| `/model-router` | Routing on or off, your limits, and this session's calls |
| `/model-router on`, `off` | Switches routing for this session |
| `/model-router view` | Opens or closes the pane |
| `/model-router usage` | What each agent ran on and cost, over 7 days or the number you add |
| `/model-router models` | Which models are in use, blocked, or resting after failed calls |
| `/model-router explain --agent NAME` | What a call would run on, and why |
| `/model-router:route [task]` | Asks Claude which model and effort fit a task |

All but the last answer without a model turn. The [guide](docs/GUIDE.md#commands) has the rest.

## Benchmark

The published round ran 24 tasks 4 times under each of 5 setups, with Claude Code 2.1.351 and the routing of 0.2.9. Every session ran on Opus 5.5 and was told to hand the work to agents. Dollars are Claude Code's list-price estimates.

| Setup, 96 runs each | Solved | Cost per solved task | Cost, all runs | Wall time, all runs |
| :- | :- | :- | :- | :- |
| Model Router (`plugin`) | 93 of 96 | $1.3423 | $124.84 | 44,255 s |
| Model Router with first runs held under Opus (`plugin-held`) | 91 of 96 | $0.8961 | $81.54 | 33,571 s |
| Claude Code's defaults, agents on Opus (`defaults`) | 92 of 96 | $1.5359 | $141.31 | 35,608 s |
| Every agent on Sonnet at `medium` (`sonnet-medium`) | 89 of 96 | $0.7438 | $66.20 | 25,858 s |
| Every agent on Haiku at `medium` (`haiku-medium`) | 90 of 96 | $0.4576 | $41.18 | 48,857 s |

Model Router cost 0.88 times what Claude Code's defaults cost, and took 1.24 times the wall time. The held version cost 0.58 times as much and took 0.94 times the wall time. Neither solved clearly more or fewer tasks.

**Read it with care.** Most of these tasks are easy enough for every model, so they can't show a loss of quality. A sentence told each session to use agents, which real prompts rarely do. And it was run before this version's rebuild. A new round on harder and more ordinary work is planned. [BENCHMARKS.md](docs/BENCHMARKS.md) has every table, the method and the limits.

## What it can't do

- It doesn't change the main conversation's model on its own, and never changes which agent runs.
- It doesn't try a failed call again. After two failures it goes around that model for a day.
- A repository's settings can turn the plugin off, and nothing in the plugin can see that. Its other settings can raise a call inside your limits, and never pass them. [SECURITY.md](docs/SECURITY.md) lists every known way past a limit.

It opens no network connection of its own, and stores no prompt and no brief. It keeps counts, models, costs, the names of changed files and each agent call's short description, all on your machine.

## Documentation

[Guide](docs/GUIDE.md) · [Questions](docs/FAQ.md) · [Security](docs/SECURITY.md) · [Performance](docs/PERFORMANCE.md) · [Architecture](docs/ARCHITECTURE.md) · [Claude Code docs](docs/CLAUDE_CODE_DOCS.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Every page](docs/README.md)

Found a bug? Open a [GitHub issue](https://github.com/crisnahine/claude-code-model-router/issues).

## License

Apache-2.0. See [LICENSE](LICENSE). Copyright 2026 Cris Nahine.
