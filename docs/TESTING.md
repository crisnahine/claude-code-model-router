<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;&middot;&nbsp; Next: <a href="ROADMAP.md">Roadmap</a></p>
<!-- End of page head. -->

# Testing

Every change passes these gates before merging. CI (`.github/workflows/ci.yml`) runs them on each pull request and push to `main`. The version check runs on pull requests only. The live evals run by hand, and CI's `eval` job runs the cases tagged `routing` weekly.

| Gate | Command | What it checks |
| :- | :- | :- |
| Unit tests | `python3 -m unittest discover -s tests` | The runtime, the eval cases offline, and the docs and benchmarks-page gates, on Linux, macOS and Windows with Python 3.9 and 3.13. |
| Mod tests | `node --experimental-strip-types --test "tests/mod/*.test.ts"` | The mod on Node 22, on the same three systems. |
| Type check | `sh tests/mod/typecheck.sh` | The mod and its test against Claude Code's mod API types, pinned to a commit. |
| Plugin validate | `claude plugin validate --strict .` and `claude plugin validate --strict plugins/model-router` | The marketplace and the plugin, warnings as errors, on Claude Code 2.1.329, 2.1.332 and latest. |
| Version | `python3 tools/plugin_version.py origin/main` | A plugin change sets a new version. |
| Docs | `python3 tools/docs_assets.py --check` | Every file the script writes is current. |
| Benchmarks page | `python3 bench/analyze.py "bench/results/*.jsonl" --out docs/BENCHMARKS.md --check` | `docs/BENCHMARKS.md` matches `bench/results/`. |
| Live evals | `claude plugin eval plugins/model-router --trust-plugin --scaffold --allow-tools Write Edit Bash` | Claude names the expected model and effort on real runs (the cases tagged `routing`), and hands work to agents or keeps a small job in the main conversation (the cases tagged `delegation`, which build a fixture folder with a script and need the edit and shell tools). Paid, so run after a routing or delegation change. |

## The interactive features by hand

The status line, `/model-router` and the session check run only in a session with a person at the prompt, which no gate above starts. They are checked by hand in a terminal session, with the plugin loaded by `--plugin-dir` and a new config folder for each case:

| Case | What happens | Claude Code |
| :- | :- | :- |
| A session on Haiku | The question shows before the first prompt, with the `Model Router` chip and the four options | 2.1.329, 2.1.332 |
| Opus, then `medium` | `/model opus` runs alone, since the effort already holds | 2.1.332 |
| Fable, then `max` | `/model fable`, then `/effort max`, which Claude Code applies to that session only | 2.1.332 |
| A session on Sonnet at `medium`; Sonnet, then `xhigh` | `/effort xhigh` runs alone | 2.1.332 |
| Stay, then "Don't ask again" | The option is written, the plugin reloads, and nothing asks again in that session | 2.1.332 |
| Esc at the first step | Nothing changes | 2.1.332 |
| A session on Opus | No question | 2.1.332 |
| `--model sonnet --effort xhigh` | No question; `/model-router` says `session: sonnet at xhigh` | 2.1.332 |
| `--model opus --effort low` | The question names Opus at low | 2.1.332 |
| A prompt given at launch | No question, during the turn or after it | 2.1.332 |
| `--continue` on that session | No question | 2.1.332 |
| One subagent call | The line under the prompt goes from `auto · mod · 0 calls` to `auto · mod · 1 call · 1 changed` | 2.1.332 |
| `/model-router`, `/model-router off`, `/model-router check on` | Each replies with no model turn, and the line under the prompt follows | 2.1.332 |

Not run by hand: the Desktop app's Code tab and the VS Code extension's panel (the Claude Code each bundles, 2.1.330 and 2.1.331, routes a call on both paths in a headless run), the web, a split-pane teammate and a background session, `--resume` and `--fork-session`, `/model-router` typed while a turn runs, a `/model` that Claude Code refuses, a `session_check` that managed settings own, an organization's default effort, and a `/config` change refused while a routed agent runs.

## Latest results

On 2026-11-28, run by hand on macOS with Python 3.9.6, Node 22.22.3 and Claude Code 2.1.332, on the tree this commit records. CI runs the same gates on Ubuntu, macOS and Windows on each push:

| Gate | Result |
| :- | :- |
| Unit tests | 942 run and pass, 2 skipped. |
| Mod tests | 92 pass. |
| Type check | Passes. |
| Plugin validate | Passes on Claude Code 2.1.332. |
| Version, docs, benchmarks page | Pass. |
| Live evals | Run by hand with a subscription login. The routing cases, run as CI runs them on this tree: 0.98 against the 0.8 threshold, each of the 6 cases scores 0.92 or more, and 16 of 18 runs pass every grader. One of the two other runs picked `general-purpose` on Sonnet where the grader wants `architect`, and in the other the review named the flaw in words the grader's pattern missed, which the pattern now covers. The same cases without the plugin score 0.23. The delegation cases are in the table below. |

The delegation cases, each on an Opus session. The third arm is a session without the plugin that a one-paragraph note tells to hand work to agents, so its agents run on its own Opus. Cost and seconds are means per run, and an empty cell is an arm that wasn't run:

| Case | Runs | Cost: plugin | No plugin | Told to hand out | Seconds: plugin | No plugin | Told to hand out |
| :- | -: | -: | -: | -: | -: | -: | -: |
| `delegate-trace-a-flow`, a flow traced across 16 files | 3 | $0.15 | $0.13 | | 32 | 18 | |
| `delegate-multi-file-change`, a feature across a small package | 3 | $0.16 | $0.18 | | 56 | 33 | |
| `complex-three-part-change`, three unrelated fixes | 3 | $0.21 | $0.14 | | 34 | 22 | |
| `complex-release-train`, seven changes, three of which pass only after another | 2 | $0.30 | $0.33 | $0.72 | 70 | 54 | 56 |
| `large-fix-sweep`, 40 fixes across 40 modules | 2 | $0.34 | $0.33 | $0.64 | 64 | 56 | 76 |
| `large-contract-audit`, 270 functions in 90 modules checked against their docstrings | 2 | $1.08 | $1.69 | $1.64 | 96 | 100 | 84 |
| `unchecked-production-settings`, a page of 38 settings read from four files, with nothing to run | 3 | $0.28 | $0.18 | $0.35 | 109 | 32 | 64 |
| `lists-every-changed-file`, a small feature whose check also rewrites a docs page | 3 | $0.15 | $0.16 | | 40 | 25 | |
| `inline-one-line-fix`, one constant changed | 3 | $0.14 | $0.11 | | 19 | 16 | |

Every run of every arm did the work right: the tests passed, the audit listed all 12 broken functions with at most 2 wrong entries, the settings page had all 38 lines right, and the reply in `lists-every-changed-file` named the page the check rewrote. With the plugin, 20 of the 21 runs of the eight jobs with more than one step started an agent, and no run of the one-line fix did. In the one run that didn't, the session wrote the settings page itself in four tool calls, under the 8,000 characters at which `strict` refuses. The agents ran on Haiku at `medium` for the trace, Haiku at `high` for the code changes and the settings page, and Sonnet at `high` for the audit. Without the plugin, only the audit's runs started an agent, on the session's Opus. Told to hand work out, the session started agents in every run, all on Opus. The plugin's arm ran on this tree on 2026-11-28 and the other two arms on 2026-11-27, on the same Claude Code version.

A session whose prompt told it to make the seven changes of `complex-release-train` itself stopped at the refusal in 3 of 3 runs and told the user the option blocks it. A session started as `model-router:scout` with `--agent`, which can't start an agent, read 24,000 characters in five calls and none was refused.

Work with nothing to run, on the settings page case: in 2 of the 3 runs with the plugin an `implementer` on Haiku wrote the page and `model-router:reviewer` on Sonnet read it against its four sources. In the third the Opus session wrote the page itself and nothing read it again. The reviewer alone, given that page with 14 lines made wrong and 2 added that don't belong, named all 16 and no right line in 3 of 3 runs, for $0.09 to $0.10 and 37 to 40 seconds a run.

A question answered from reading alone, with nothing written (`report-only-production-values`, ten settings that each have a trap): with the plugin all ten values were right in 6 of 6 runs, for $0.19 and 29 seconds a run on this tree. In 4 of them the session read the five files itself, and in 2 a subagent on Sonnet at `high` did. Without the plugin 3 of 3 runs were right, for $0.15 and 24 seconds. `model-router:scout` alone on Haiku had all ten right in 5 of 5 runs, for $0.003 to $0.004 and 13 to 16 seconds a run, each value with its file and line.

Three tasks from `bench/tasks`, each one long chain of work that hidden tests grade, on an Opus session:

| Task | Plugin | No plugin |
| :- | :- | :- |
| `perf-nlogn-rewrite`, a rewrite for speed | Passes in 2 of 2 runs, $0.53 and 390 seconds a run | Passes, $0.31, 109 seconds |
| `migrate-ledger-v3`, a data migration | Passes, $0.45, 137 seconds | Passes, $0.64, 199 seconds |
| `cachefix-stale-across-services`, a stale cache across services | Passes, $0.49, 96 seconds | Passes, $0.37, 65 seconds |

With the plugin the session planned and one `implementer` on Sonnet at `high` did the work.

The largest task measured is a feature on a copy of this repository. The copy's tests and docs describe the `delegation` option and its plugin code doesn't have it. The session has to write the option across eight files so that 669 unit tests and 88 mod tests pass, and may not change the tests or the docs. Without the plugin, 1 run passed, for $1.86 in 878 seconds. With the plugin, 5 of 7 runs passed, for $0.71 to $0.89 and 639 to 1,043 seconds a run. In each the session planned and one `implementer` on Sonnet at `high` wrote the code. The 2 runs that failed each failed 1 of the 669 tests, for the same reason. The copy's `tools/docs_assets.py` writes the docs pages whatever argument it gets, the implementer ran it with `--help`, its report said the docs were untouched, and the copy has no git history to diff against. This repository's tool now takes only `--check`. The 7 runs span three builds of this branch, and the one on this tree passed for $0.76 in 853 seconds.

Measured on the binary against a local endpoint that stands in for the API, so no model ran:

- Without the plugin, a subagent whose call names no model runs on the session's own model and effort.
- With `min_tier` set to `sonnet` on an Opus session at `high`, a call that names Haiku at `medium` runs on Sonnet at `medium`, one that names Haiku at `high` or nothing runs on Sonnet at `high`, `scout` and `Explore` run on Sonnet at `medium`, and a call that names Opus stays on Opus. With `max_tier` set to `haiku` as well, the call stays on Haiku.

Not measured on this tree: a session at `xhigh`, live teammates and workflow agents, a teammate in a terminal pane of its own, a live run on Windows or Linux, and `min_tier` on a paid task.

Live runs of the plugin, each a headless session that made an Agent call:

| Where | What ran |
| :- | :- |
| macOS, Claude Code 2.1.332, a subscription login | The 18 routing eval runs, the 27 delegation and `unchecked` eval runs and one run of the repository task, with the plugin, on this tree. |
| macOS, Claude Code 2.1.332, an API key | The 300 runs of the judged benchmark rounds, at `4659b73`. |
| The Claude Code inside the Desktop app (2.1.330) and the VS Code extension (2.1.331) | A call routed on the mod path and on the fallback path, on 0.2.0. |
| A Linux container (Debian 12, Python 3.11) with Claude Code 2.1.332 | A call routed on each path, on 0.2.0. |
| The Python Agent SDK 0.2.189 | A call routed through the mod, on 0.2.0. |
