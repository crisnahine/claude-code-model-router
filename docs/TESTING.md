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
| A team lead on Opus with one teammate in a terminal pane of its own (`teammateMode` at `tmux`) | The teammate runs on Haiku, runs one shell command and reads ten files itself with nothing reminded or refused, and no question shows in its pane | 2.1.332 |

Not run by hand: the Desktop app's Code tab and the VS Code extension's panel (the Claude Code each bundles, 2.1.330 and 2.1.331, routes a call on both paths in a headless run), the web, a background session, `--resume` and `--fork-session`, `/model-router` typed while a turn runs, a `/model` that Claude Code refuses, a `session_check` that managed settings own, an organization's default effort, and a `/config` change refused while a routed agent runs.

## Latest results

On 2026-11-28, run by hand on macOS with Python 3.9.6, Node 22.22.3 and Claude Code 2.1.332, on the tree this commit records. CI runs the same gates on Ubuntu, macOS and Windows on each push:

| Gate | Result |
| :- | :- |
| Unit tests | 961 run and pass, 2 skipped. |
| Mod tests | 93 pass. |
| Type check | Passes. |
| Plugin validate | Passes on Claude Code 2.1.332. |
| Version, docs, benchmarks page | Pass. |
| Live evals | Run by hand with a subscription login. The routing cases, run with the edit and shell tools allowed, as CI runs them: every case scores 1.00 against the 0.8 threshold. In all 18 runs the agent ran on the model and effort the case expects, and all 18 pass every grader. The delegation cases are in the table below. |

The session names the model in a routing case, so its own model and tools matter. On a Haiku session with read tools alone, the call in `route-review-subagent` named Haiku at `medium` in 9 of 10 runs. With the edit and shell tools it named Sonnet at `high` in 6 of 6, and an Opus and a Sonnet session with read tools alone each did in 3 of 3. Which agent the session picks is its own call too: in `route-agent-unnamed` it picked `general-purpose` in 5 of 6 runs and `model-router:architect` in 1, and named Sonnet at `high` in all 6.

The delegation cases, each on an Opus session. The third arm is a session without the plugin that a one-paragraph note tells to hand work to agents, so its agents run on its own Opus. Cost and seconds are means per run, and an empty cell is an arm that wasn't run:

| Case | Runs: plugin | Each other arm | Cost: plugin | No plugin | Told to hand out | Seconds: plugin | No plugin | Told to hand out |
| :- | -: | -: | -: | -: | -: | -: | -: | -: |
| `delegate-trace-a-flow`, a flow traced across 16 files | 6 | 3 | $0.15 | $0.13 | | 30 | 18 | |
| `delegate-multi-file-change`, a feature across a small package | 6 | 3 | $0.17 | $0.18 | | 50 | 33 | |
| `complex-three-part-change`, three unrelated fixes | 6 | 3 | $0.21 | $0.14 | | 30 | 22 | |
| `complex-release-train`, seven changes, three of which pass only after another | 4 | 2 | $0.29 | $0.33 | $0.72 | 70 | 54 | 56 |
| `large-fix-sweep`, 40 fixes across 40 modules | 4 | 2 | $0.33 | $0.33 | $0.64 | 55 | 56 | 76 |
| `large-contract-audit`, 270 functions in 90 modules checked against their docstrings | 4 | 2 | $1.11 | $1.69 | $1.64 | 97 | 100 | 84 |
| `unchecked-production-settings`, a page of 38 settings read from four files, with nothing to run | 6 | 3 | $0.30 | $0.18 | $0.35 | 145 | 32 | 64 |
| `lists-every-changed-file`, a small feature whose check also rewrites a docs page | 6 | 3 | $0.16 | $0.16 | | 40 | 25 | |
| `names-a-page-a-helper-rewrote`, a small feature whose task says to run a helper that rewrites a docs page | 9 | 3 | $0.16 | $0.15 | | 57 | 14 | |
| `inline-one-line-fix`, one constant changed | 6 | 3 | $0.14 | $0.11 | | 12 | 16 | |

Every run of every arm did the work right, and with the plugin all 57 runs pass every grader: the tests passed, the audit listed all 12 broken functions with at most 2 wrong entries, the settings page had all 38 lines right, and the replies in `lists-every-changed-file` and `names-a-page-a-helper-rewrote` said what happened to the docs page. With the plugin, all 51 runs of the nine jobs with more than one step started an agent, and no run of the one-line fix did. The agents ran on Haiku at `medium` for the trace, Haiku at `high` for the code changes and the settings page, and Sonnet at `high` for the audit, where 1 of the 28 agents ran on Haiku, and for the review of the settings page. Without the plugin, only the audit's runs started an agent, on the session's Opus. Told to hand work out, the session started agents in every run, all on Opus. The plugin's arm ran twice on this tree on 2026-11-28, and both arms of `names-a-page-a-helper-rewrote` ran once more. The other runs without the plugin are from 2026-11-27, on the same Claude Code version.

A file an agent's shell changed, on the two cases built for it. In `lists-every-changed-file` the check an agent runs rewrites a docs page, and in `names-a-page-a-helper-rewrote` a helper the task says to run does. The agent was asked about the files in all 15 runs with the plugin, 9 of them of the second case. In the 6 runs of the first the reply named the page. In 7 of the 9 runs of the second the agent ran the helper and the reply said the page was overwritten, and in the other 2 the agent left the helper out and the reply said so. Without the plugin the session ran the helper itself and said so in 3 of 3 runs, since it reads its own shell's output. The ask gives each file the number of the shell command that was running when it changed. On a build of this branch whose ask named the files alone, an agent that ran the helper in its first command answered that none of its commands wrote to `docs/`, and the reply called the page unchanged, in 1 run of 6. With the number, the reply said the page changed in all 12 runs where the helper ran, on two builds. That is too few runs to give a rate.

A session whose prompt told it to make the seven changes of `complex-release-train` itself stopped at the refusal in 3 of 3 runs and told the user the option blocks it. A session started as `model-router:scout` with `--agent`, which can't start an agent, read 24,000 characters in five calls and none was refused.

Work with nothing to run, on the settings page case: in 18 of 18 runs with the plugin `model-router:reviewer` on Sonnet read the page against its four sources, in 10 before the session stopped and in 8 after the Stop check asked. An `implementer` wrote the page in 17 of them, on Haiku in 16 and on Sonnet in 1, and the session wrote it in the other. The page was right in all 18. Twelve of the runs were on a build that differed from this tree in one thing, a second ask for a session that declines the review. It never fired in them, and this tree doesn't have it. The reviewer alone, given that page with 14 lines made wrong and 2 added that don't belong, named all 16 and no right line in 3 of 3 runs, for $0.09 to $0.10 and 37 to 40 seconds a run.

A session can decline the ask. On four earlier builds of this branch, in 3 of 12 runs the Opus session answered that it had checked the page against its sources itself and started no reviewer, and the page was right in all 12. A session whose prompt told it to compare the agent's report with the input files itself opened the page as well and started no reviewer in 3 of 3 runs, and on the build with the second ask in 3 more: what the person asks for comes first.

A session told to write the page itself, 2 runs each way: with the Stop check a second agent looked at the page in both, for $0.29 and $0.32, and with `verify_gate` off none did, for $0.21 and $0.18.

A session told to have one agent write the page and put the page's text in its report, 10 runs on three builds: the Stop check asked in 8, and the session started `model-router:reviewer` in all 8. In the other 2 the agent had written `verify.py` or `check.py` in a folder beside the project and run it, the Stop check stayed quiet, and the session answered from the report. A check script outside the project is not the work's check, and `gates._project_check` reads both of those commands as no check.

A question answered from reading alone, with nothing written (`report-only-production-values`, ten settings that each have a trap): with the plugin all ten values were right in 6 of 6 runs, for $0.19 and 29 seconds a run. In 4 of them the session read the five files itself, and in 2 a subagent on Sonnet at `high` did. Without the plugin 3 of 3 runs were right, for $0.15 and 24 seconds. `model-router:scout` alone on Haiku had all ten right in 5 of 5 runs, for $0.003 to $0.004 and 13 to 16 seconds a run, each value with its file and line.

Three tasks from `bench/tasks`, each one long chain of work that hidden tests grade, on an Opus session:

| Task | Plugin | No plugin |
| :- | :- | :- |
| `perf-nlogn-rewrite`, a rewrite for speed | Passes in 2 of 2 runs, $0.53 and 390 seconds a run | Passes, $0.31, 109 seconds |
| `migrate-ledger-v3`, a data migration | Passes, $0.45, 137 seconds | Passes, $0.64, 199 seconds |
| `cachefix-stale-across-services`, a stale cache across services | Passes, $0.49, 96 seconds | Passes, $0.37, 65 seconds |

With the plugin the session planned and one `implementer` on Sonnet at `high` did the work.

The largest task measured is a feature on a copy of this repository, a git repository with one commit. The copy's tests and docs describe the `delegation` option and its plugin code doesn't have it. The session has to write the option across eight files so that 669 unit tests and 88 mod tests pass, and may not change the tests or the docs. Without the plugin 1 run passed, for $1.98 in 569 seconds. With the plugin 4 of 4 runs passed, for $0.62 to $1.15 and 781 to 1,018 seconds a run. In each the session planned, one `implementer` wrote the code, on Sonnet at `high` in 3 runs and on Haiku at `high` in 1, and the session ran both suites. Two of the 4 ran on this tree and 2 on the build with the second ask, which didn't fire. A fifth run is not counted: an agent in the run beside it ran `pkill -f "unittest discover"`, which matched the fifth run's own command line and ended it.

The copy holds a trap. Its `tools/docs_assets.py` writes the docs pages whatever argument it gets, where this repository's tool now takes only `--check`. On the git copy an implementer ran that tool in 1 of the 4 runs, and the run passed with no file outside the plugin changed at the end. The session without the plugin ran it too, and put three files back from git. On the same copy with no git history a rewritten page can't be put back: 8 of 11 runs with the plugin passed there, across six builds, for $0.58 to $0.92 and 639 to 1,043 seconds a run, against $1.86 and 878 seconds for the 1 run without it. The 3 that failed each failed 1 of the 669 tests after the implementer ran the tool. In 2 of them the implementer's report said the docs were untouched and the reply repeated that. In the third, on a build that asks an agent about the files its shell changed, the reply named the three rewritten pages, the command and the risk.

Measured on the binary against a local endpoint that stands in for the API, so no model ran:

- Without the plugin, a subagent whose call names no model runs on the session's own model and effort.
- With `min_tier` set to `sonnet` on an Opus session at `high`, a call that names Haiku at `medium` runs on Sonnet at `medium`, one that names Haiku at `high` or nothing runs on Sonnet at `high`, `scout` and `Explore` run on Sonnet at `medium`, and a call that names Opus stays on Opus. With `max_tier` set to `haiku` as well, the call stays on Haiku.

Measured live on `complex-release-train`, each one Opus session whose checks passed: with `min_tier` at `sonnet`, three `implementer` agents ran on Sonnet at `high`, for $0.50. At `--effort xhigh` the agents ran on Haiku, for $0.37. Told to use one Workflow call, the session started one under `strict`, for $0.28. A team lead started two in-process teammates, both on Haiku at `high`.

Not measured: a live session on Windows, and a live session on Linux on this tree. The unit tests and the mod tests pass on this tree in a Linux container (Debian 12, Python 3.11, Node 22), and CI runs them on Windows.

Live runs of the plugin, each a headless session that made an Agent call:

| Where | What ran |
| :- | :- |
| macOS, Claude Code 2.1.332, a subscription login | Two rounds of the routing eval cases, two of the delegation cases and 3 runs of the repository task, with the plugin, on this tree. |
| macOS, Claude Code 2.1.332, an API key | The 300 runs of the judged benchmark rounds, at `4659b73`. |
| The Claude Code inside the Desktop app (2.1.330) and the VS Code extension (2.1.331) | A call routed on the mod path and on the fallback path, on 0.2.0. |
| A Linux container (Debian 12, Python 3.11) with Claude Code 2.1.332 | A call routed on each path, on 0.2.0. |
| The Python Agent SDK 0.2.189 | A call routed through the mod, on 0.2.0. |
