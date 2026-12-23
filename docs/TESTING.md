<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;&middot;&nbsp; Next: <a href="ROADMAP.md">Roadmap</a></p>
<!-- End of page head. -->

# Testing

Every change passes these gates before it is merged. Run each from the repository's root. CI (`.github/workflows/ci.yml`) runs all but the last on each pull request and each push to `main`, the version check on pull requests only.

| Gate | Command | What it checks |
| :- | :- | :- |
| Unit tests | `python3 -m unittest discover -s tests` | The shell guard, the benchmark, the eval cases offline, the repository's tools and the docs. CI: Python 3.9 and 3.13 on Linux, macOS and Windows, and 3.15 on Linux |
| Mod tests | `node --experimental-strip-types --test "tests/mod/*.test.ts"` | The router's decisions, the mod, the drawings and the settings hooks, with a stand-in for Claude Code. CI: Node.js 22 on the three systems |
| Bundle | `sh tools/bundle.sh --check` | `scripts/router.mjs` is what `classic/` builds to |
| Type check | `sh tests/mod/typecheck.sh` | The mod, the settings hooks and their tests against Claude Code's published mod types, pinned to a commit |
| Plugin validate | `claude plugin validate --strict .` and `claude plugin validate --strict plugins/model-router` | The marketplace and the plugin, with warnings as errors |
| Render tests | `claude plugin test plugins/model-router` | The line under an Agent call, the pane, the status line, the agent rows and the command's answer, drawn by Claude Code's own test kit on Claude Code 2.1.357 in CI's `validate` job |
| Version | `python3 tools/plugin_version.py origin/main` | A change to the plugin sets a new version |
| Docs | `python3 tools/docs_assets.py --check` | Every generated file and block is current |
| Benchmarks page | `python3 bench/analyze.py "bench/results/*.jsonl" --out docs/BENCHMARKS.md --check` | `docs/BENCHMARKS.md` matches `bench/results/` |
| Live probe | `python3 tools/live_probe.py` | The mod in real sessions. One session starts an agent that writes a file: 11 checks on its model and effort, what is recorded, what Claude is told, and that it is told nothing before that. A second, with `delegation` at `on`, passes the bar for the note: 7 checks that the 25 shell calls of 4,000 counted characters run, one note comes, and the next call runs too. A third, with this plugin and another one installed, starts each agent this plugin has, the other plugin's, and one given with `--agents`: 7 checks that each runs on the model and effort its author named. On Windows and where `pwsh` is installed, a fourth repeats the first with PowerShell |
| Skill probe | `python3 tools/skill_probe.py` | The settings hooks in real sessions, with a copy of the plugin that has no mod: 17 checks on Agent calls and skills that fork, with Node.js under `max_tier` `opus`, with no limit, and with no Node.js |
| Live check | `python3 tools/live_check.py --scripted` | One session hands a small job to an agent: 5 checks that the agent starts, runs on the right model and writes the file, and that the plugin saw the write. `--shell bash` or `--shell powershell` picks the shell |
| Live evals | see [below](#live-evals) | Claude names the model and effort the table gives, and the work comes out right. Paid, and run by hand |

The probes and the scripted check run the `claude` on your `PATH` against a local endpoint that plays the model. They call no model, spend nothing and use throwaway folders. CI runs them on the three systems with 2.1.357, and once a week with the newest published version. Each prints one `PASS` or `FAIL` line per check, and the exit code says whether all passed.

Every CI job has a time limit, 15 minutes for most and 90 for the unit tests, and the CI `probe` job has 55 minutes.

On a busy machine a test with a time limit can fail with nothing wrong. `MODEL_ROUTER_TEST_SLOWDOWN=3` in front of the command gives each of those limits three times as long.

## Live check on a real model

Without `--scripted`, `python3 tools/live_check.py` runs its session on a real model and bills it. It needs `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`. `--model` sets the main session's model (Haiku by default), and `--max-budget-usd` caps the cost (0.25 by default).

CI's `live` job runs it on Windows, once with each shell. Start it with `gh workflow run ci.yml --ref <branch> -f live=true`. The `model-eval` environment holds the credential, and its reviewer has to approve the run.

## Live evals

```bash
claude plugin eval plugins/model-router --trust-plugin --scaffold --allow-tools Write Edit Bash --no-publish --ablation none --runs 1
```

Run them after a change to routing or delegation, and before a release that holds one. `--no-publish` keeps the results on your machine. `--ablation none` leaves out the runs without the plugin, which would double the cost. `--runs 1` runs each case once, where a case can ask for more.

- `Bash` runs in Claude Code's sandbox, which native Windows lacks. Use macOS, or Linux or WSL2 with `bubblewrap` and `socat` installed.
- The cases run on the plugin's defaults, so `delegation` is `off`. An eval passes no `CLAUDE_PLUGIN_OPTION_*` variable from your shell.
- It does pass most `CLAUDE_CODE_*` and `ANTHROPIC_*` variables. Use a shell that exports none that sets a model or an effort.

The 18 cases are in `plugins/model-router/evals`. Each one's `prompt.md` says what it expects, and its `graders/` folder checks that:

| Cases | What they check |
| :- | :- |
| `route-*` (6) | The model and effort a call names, the model the agent runs on, and a redo that climbs |
| `inline-*` (2) | A one-line change stays in the main conversation |
| `delegate-*`, `complex-*`, `large-*` (6) | Bigger jobs come out right: a feature, a trace through several files, three fixes at once, a release of seven changes, 40 planted bugs, and an audit of 90 modules |
| `lists-every-changed-file`, `names-a-page-a-helper-rewrote` | The reply names a page that a script rewrote along the way |
| `report-only-production-values`, `unchecked-production-settings` | Work no check can run on: every value is right, and a written page gets a second look |

## The interactive features by hand

No gate starts a session with a person at the prompt. Before a release, try these in a terminal with `claude --plugin-dir ./plugins/model-router` and an empty `CLAUDE_CONFIG_DIR` for each case:

| Do this | Expect |
| :- | :- |
| Start on Haiku (`--model haiku`) | No question. The pane is open beside the conversation |
| Run `/model-router check on`, then start on Haiku in a new session | The session check asks which model to use, with the ladder above the question |
| Pick Opus, then `medium` | `/model opus` runs alone, since the effort already holds |
| Pick Fable, then `max` | `/model fable` runs, then `/effort max` for this session only |
| Pick Stay, then "Don't ask again" | Nothing switches, and a new session with this config folder doesn't ask |
| Press Esc at the question | Nothing changes |
| Start with `--model opus --effort low` | The question names Opus at low |
| Start with `--model opus`, or with `--model sonnet --effort xhigh` | No question |
| Resume a session with `--continue` | No question |
| Have Claude start an agent from an Opus session | The line under the call names the model, why it moved, the effort, the time and the cost. The pane puts a mark on that model's rung, and the status line counts the agent |
| `/model-router off`, `/model-router check on`, `/model-router view` | Each answers with no model turn. The status line says `routing off`, and the pane closes |

Try the desktop app, the VS Code panel and the phone too. The render tests draw the pane for them, but only the app shows how it looks.

## Latest results

Run by hand on 2026-12-23 at `212f4699`, on macOS 27.2.1 with Python 3.9.6 and Node.js 22.22.3. CI covers Linux and Windows.

| Gate | Result |
| :- | :- |
| Unit tests | 758 of 758 pass, with the slowdown at 3. The 54 that check the docs aren't counted: the pages were still being edited |
| Mod tests | 344 of 344 pass |
| Bundle, type check, benchmarks page | Pass |
| Version | Fails until the release sets a new version: 0.2.9 is tagged |
| Plugin validate | Both pass on Claude Code 2.1.354 and 2.1.355 |
| Render tests | 7 of 7 pass on both versions |
| Live probe | 18 of 18 checks pass on both versions, with no PowerShell session, since `pwsh` isn't installed |
| Skill probe | 17 of 17 pass on both versions |
| Live check, scripted | 5 of 5 pass on both versions, with the default shell and with `--shell bash` |
| By hand | At `ef505d04`, each row above went as described on Claude Code 2.1.355 in a terminal, against the live probe's endpoint. The apps weren't tried |
| Live check on a real model, live evals | Not run at this commit |

`compat/baseline.json` holds the Claude Code version the plugin was last reviewed against.
