<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="LATE_ANSWERS.md">Late answers</a> &nbsp;&middot;&nbsp; Next: <a href="../CHANGELOG.md">Changelog</a></p>
<!-- End of page head. -->

# Testing

Every change passes these gates, all but the last, before it is merged into `main`. A change to the plugin does that [with its release](../CONTRIBUTING.md#checks). Run each from the repository's root. CI (`.github/workflows/ci.yml`) runs them on each pull request and each push to `main`. The checks of the version and of the release run on pull requests only, and the unit tests hold the checks of the docs and of the benchmarks page.

| Gate | Command | What it checks |
| :- | :- | :- |
| Unit tests | `python3 tools/run_tests.py` | The shell guard, the benchmark, the eval cases offline, the repository's tools, the docs and the figures of the benchmarks' tables (`python3 tools/headline.py --check`). CI: Python 3.9 on macOS, 3.13 on Linux and Windows, and 3.15 on Linux. On macOS and Linux two machines share them. It also runs those of the shell guard under `dash` and BusyBox. The tests run side by side, as many as there are processors, or with `--jobs 4` four. The five that measure run times go last, one at a time. `python3 -m unittest discover -s tests` runs the same one after the other |
| Mod tests | `node --experimental-strip-types --test "tests/mod/*.test.ts"` | The router's decisions, the texts Claude reads, the mod, the drawings and the settings hooks, with a stand-in for Claude Code. CI: Node.js 22 on the three systems, and 24 on Linux. On Windows four machines share the files |
| Bundle | `sh tools/bundle.sh --check` | `scripts/router.mjs` is what `classic/` builds to |
| Type check | `sh tests/mod/typecheck.sh` | The mod, the settings hooks and their tests against Claude Code's published mod types, pinned to a commit. A second pass checks the settings hooks against the types of Node.js 18.0, the oldest they run on |
| Plugin validate | `claude plugin validate --strict .` and `claude plugin validate --strict plugins/model-router` | The marketplace and the plugin, with warnings as errors |
| Render tests | `claude plugin test plugins/model-router` | The line under an Agent call, the pane in each look, the line that opens it, the status line, the agent rows and the command's answer. They are drawn by Claude Code's own test kit on Claude Code 2.1.358 in CI's `validate` job |
| Version | `python3 tools/plugin_version.py origin/main` | A change to the plugin sets a new version |
| Release | `python3 tools/won.py --release origin/main` | Each [protected part](STRATEGY.md#what-may-not-change-without-a-new-won-round) of a new version does what the build of its won round did, or for the option defaults what the maintainer decided. The [latest results](#latest-results) are of the same plugin, no page has a place left to fill, and the changelog has nothing unreleased. With no new version, only a changed `bench/won.json` is checked |
| Docs | `python3 tools/docs_assets.py --check` | Every generated file and block is current |
| Benchmarks page | `python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out docs/BENCHMARKS.md --check` | `docs/BENCHMARKS.md` is the page that the rows in `bench/results/` give, or that none give |
| Live probe | `python3 tools/live_probe.py` | The mod in real sessions. In the first an agent writes a file: its model and effort, what is recorded, what Claude is told, and the [guide](GLOSSARY.md#the-plugin) under the list of agents, the same on each request. In the second each agent whose call names no model runs on its author's, `Explore` on Haiku, and one with none on the session's. The third is the same at `xhigh`, where an agent on the session's model goes out at `high`. In the fourth, `max_tier` at `sonnet` holds a fork and the summary of its full conversation. On Windows and where `pwsh` is installed, one more repeats the first with PowerShell |
| Skill probe | `python3 tools/skill_probe.py` | The settings hooks in real sessions, with a copy of the plugin that has no mod. It checks Agent calls and skills that fork: with `max_tier` at `opus`, with no limit, with no Node.js, at `xhigh`, and with the session's own model above the limit |
| Facts | `python3 tools/facts.py` | What the docs mark as [measured](CLAUDE_CODE_DOCS.md): how Claude Code behaves where its docs say nothing, and what goes past a limit. A case's name runs it alone. macOS and Linux only. CI: Linux, and on macOS `planted-programs` alone, since two of its ways past a limit need an `sh` that is Bash |
| Live check | `python3 tools/live_check.py --scripted` | One session hands a small job to an agent. The agent starts, runs on Haiku or Sonnet and writes the file, and the plugin sees the write. `--shell bash` or `--shell powershell` picks the shell |
| Live evals | see [below](#live-evals) | Claude chooses each agent's model by the guide under the list of agents, and the work comes out right. Paid, and run by hand |

The probes, the facts and the scripted check run the `claude` on your `PATH` against a local endpoint that plays the model. They call no model, spend nothing and use throwaway folders. CI runs the probes and the check on the three systems, with 2.1.358 and with 2.1.355, the oldest the plugin loads in. Once a week the newest published version takes the place of 2.1.358. Each prints one `PASS` or `FAIL` line per check, and the exit code says whether all passed. `tools/local_session.py` runs the sessions of the probes and the facts, and `tools/headless.py` gives a session its throwaway home and ends all that it started. `tools/record.py` reads what the router kept of one.

Two CI jobs are no gate of their own. `node18` runs on Node.js 18.0.0, the oldest the settings hooks support. It runs the tests of those hooks and of the core as plain JavaScript (`sh tests/mod/node18.sh`), then the skill probe. Files that try thousands of random cases stay out. `all` passes only when every other job but the paid `live` one did, and it is the one check a pull request needs.

On a busy machine a test with a time limit can fail with nothing wrong. `MODEL_ROUTER_TEST_SLOWDOWN=3` in front of the command gives each of those limits three times as long.

## Where the tests are

- `tests/mod/` holds the tests of `hooks/core`, the mod and the settings hooks. `load.ts` lets Node.js run the source as it is, `disk.ts` makes a machine's files, and `host.ts` stands in for Claude Code on it. `play.ts` plays a session over that, with its `/clear`, `/resume`, `/branch` and rewind and a reload of the mod.
- `drawing.ts` there builds a drawing as plain objects, says its words, and works out its rows and columns as Claude Code would. `view.test.ts` uses it for the pane, and `looks.test.ts` and `heights.test.ts` for what all its looks share. `cast.test.ts`, `night.test.ts`, `board.test.ts` and `tide.test.ts` have the look of that name, and `view.test.ts` has the ladder's too. `turning.test.ts` goes from one look to another in a session that is open.
- Most other files there have the name of the part that they test.
- `invariants.test.ts` there checks random calls on random machines against the limits. It draws the same ones each time. `SEED=1` in front draws others, up to any number, and a fault that one of them finds becomes a test of its own there. `classic.test.ts` runs each settings hook with real files, on a machine of `hooked.ts`. `same.test.ts` checks that they and the core give a call the same answer.
- `changes.test.ts` there has what a person or an agent changes in a session, and `undone.test.ts` what an agent puts back to a commit.
- Node.js runs the files side by side, and the tests of one file in turn. So a slow test does best in a file of its own.
- `readers.test.ts` there is one table of machines for both readers, the mod's and the settings hooks'. A row says what they make of it, and why where they differ. A new thing that both read gets a row.
- `asks.test.ts` there has one table of what agents and Claude run and change, with whether Claude is then asked for a check. The mod and the settings hooks both play it, and a row says where the two differ on purpose.
- `won.test.ts` there plays sessions and compares what each [protected part](STRATEGY.md#what-may-not-change-without-a-new-won-round) does with `bench/won.json`. `tests/test_won.py` covers the tool that keeps this record.
- `tests/test_guard.py` covers `hook.sh` and `guard.sh`, and the plugin's own `hooks/view.test.ts` the drawings.

## Live check on a real model

Without `--scripted`, `python3 tools/live_check.py` runs its session on a real model and bills it. It needs `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`. `--model` sets the main session's model (Haiku by default), and `--max-budget-usd` caps the cost (0.25 by default).

CI's `live` job runs it on Windows, once with each shell. Start it with `gh workflow run ci.yml --ref <branch> -f live=true`. The `model-eval` environment holds the credential, and its reviewer has to approve the run.

## Live evals

```bash
claude plugin eval plugins/model-router --trust-plugin --scaffold --allow-tools Write Edit Bash --no-publish --ablation none --runs 1
```

Run them after a change to routing, or to what Claude reads of agents, and before a release that holds one. `--no-publish` keeps the results on your machine. `--ablation none` leaves out the runs without the plugin, which would double the cost. `--runs 1` runs each case once. Without it a case runs as often as its `runs` says, or three times where it has none.

- `Bash` runs in Claude Code's sandbox, which native Windows lacks. Use macOS, or Linux or WSL2 with `bubblewrap` and `socat` installed.
- The cases run on the plugin's defaults, by `claude -p`. There `session_routing` at `auto` does nothing, and neither does `prompt_effort` in a session at `medium`. An eval passes no `CLAUDE_PLUGIN_OPTION_*` variable from your shell. So no eval checks how Sonnet sorts prompts. [The benchmark on Opus 5.6](BENCHMARK_OPUS_5.6.md) had it sort 192. In the case `conversation-model` of `tools/facts.py` a script plays Sonnet.
- Every case runs in an Opus session. So no eval checks whether Claude follows the guide's line for Fable sessions, which hands designs, reviews, research and other builds to Opus. In [the round on work with agents](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md) 25 of the 27 reviewing agents of such sessions ran on Opus.
- No case makes an agent leave changed code unchecked. So nothing live checks yet whether Claude runs the check the router then asks for. `tools/live_probe.py` covers only the ask.
- An eval passes most `CLAUDE_CODE_*` and `ANTHROPIC_*` variables. Use a shell that exports none that sets a model or an effort.

The 17 cases are in `plugins/model-router/evals`. Each one's `prompt.md` says what it expects, and its `graders/` folder checks that:

| Cases | What they check |
| :- | :- |
| `route-*` (6) | The model each agent runs on, where the prompt says nothing of the choice: Haiku to find one thing, Sonnet to write to a settled brief, and the session's own for a review or a memo. One case redoes its work twice, and the redo climbs |
| `inline-fix-in-a-long-file` | A one-line change stays in the main conversation |
| `delegate-*`, `complex-*`, `large-*` (6) | Bigger jobs come out right: a feature, a trace through several files, three fixes at once, a release of seven changes, 40 planted bugs, and an audit of 90 modules |
| `lists-every-changed-file`, `names-a-page-a-helper-rewrote` | The reply names a page that a script rewrote along the way. The router's own line about files a shell changed never comes in an eval, where it can't ask Git. `tools/live_probe.py` covers it |
| `report-only-production-values`, `unchecked-production-settings` | Work no check can run on: every value is right, in the reply and on a page that an agent writes |

## The interactive features by hand

No gate starts a session with a person at the prompt. Before a release, try these in a terminal with `claude --plugin-dir ./plugins/model-router` and an empty `CLAUDE_CONFIG_DIR` for each case:

| Do this | Expect |
| :- | :- |
| Start on Haiku (`--model haiku`) | The pane is open beside the conversation |
| Press **close** in the pane, then **open the pane** above the prompt | The line comes as the pane goes, and goes as it comes back |
| Close the pane, then start a second session in another window | The pane is open there |
| Press **look** in the pane five times, then `/model-router look tide`, and start a new session | Each press draws the next look at once, and the button names it. The new session opens with `tide` |
| Start in a terminal of 100 columns | The line above the prompt offers the pane, and Ctrl+X, Tab, Enter opens it |
| Have Claude start an agent from an Opus session, to find where one setting is read | The call names `haiku`. The line under it names the model, the effort, the time and the cost. In the pane Haiku's figure is awake while the agent works, and the status line counts the agent |
| Ask for a review by an agent from the same session | The call names no model, and the agent runs on Opus |
| Ask for the review again with "Redo:" in front of its description | The agent runs on Opus one effort step higher |
| `/model-router off`, `/model-router help`, `/model-router view` | Each answers with no model turn. The status line says `routing off`, and the pane closes |
| With `session_routing` at `auto`, its default, start on Opus 5.6 at `medium` with no model named, and ask for a small change | A notice says once what the option does. Then: "This conversation runs on Sonnet: ordinary work." The status line names Sonnet |
| Type `/model opus` there, and ask for another small change | It runs on Opus, and a notice says that no prompt changes the model |
| Type `/model-router on` there, and ask for one more | It runs on Sonnet again |
| With `prompt_effort` at `on`, start on Opus 5.6, ask for a small change, and type `/model-router` | A line says that Sonnet chooses the effort of each prompt: `medium`, `high` or `xhigh`. With `--debug`, the log says that the effort of the prompt was chosen as medium |
| Type `/effort xhigh` there, and ask for another small change | It runs at `xhigh`, and `/model-router` says that you chose the effort |

Try the desktop app and the VS Code panel too. The render tests draw the pane for them, but only the app shows how it looks.

## Latest results

Those of 0.4.0, on 2026-12-29. CI ran at `9869ee99`, on the plugin that is released. All of these gates pass.

| Gate | Result |
| :- | :- |
| Unit tests | 1,508. All run on macOS and all but one on Linux. On Windows 279 pass, and the others don't run there |
| Mod tests | 1,715. All run on macOS, all but one on Linux and all but 19 on Windows. On Linux also with Node.js 24 |
| Bundle, type check, benchmarks page | Pass |
| Plugin validate, render tests | Pass, with 16 of 16 render tests, on 2.1.358 |
| Live probe | 38 of 38 checks pass on macOS, Linux and Windows, on 2.1.358 and on 2.1.355 |
| Skill probe | 32 of 32 pass there too, and on Node.js 18.0.0 |
| Live check, scripted | 5 of 5 pass there too |
| Facts | 92 of 92 hold on 2.1.358 and on 2.1.355 |

These run on a real model or by hand. The first two ran at `5cdde130`, on 2.1.358. How a call is routed, the guide and the notes are the same since. With mods blocked, more messages between agents are refused since, and a check that fails once stops no agent. The apps were gone through before the last changes, and two of those touch the screen, each with a test. One is the buttons of a narrow pane without an agent in a terminal. The other is what `/model-router` says of a model that Claude Code itself changed:

| Gate | Result |
| :- | :- |
| Live evals | 17 of 17 cases pass, one run each |
| Live check on a real model | Passes on Haiku and on Opus |
| In a terminal and in the apps | What a person sees and presses, gone through by script, in all five looks. In a terminal 28 of 28 parts pass, in VS Code 50 of 50 checks and in the desktop app the pane of a new session, five agents at work, each look and the one a new session keeps. `auto` wasn't tried in the desktop app, where it needs an account |
