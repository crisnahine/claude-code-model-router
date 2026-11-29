<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;&middot;&nbsp; Next: <a href="ROADMAP.md">Roadmap</a></p>
<!-- End of page head. -->

# Testing

Every change passes these gates before merging. CI (`.github/workflows/ci.yml`) runs them on each pull request and push to `main`. The version check runs on pull requests only. The live evals are paid, so they run by hand before each release that changes routing or delegation, and their results are below. CI's `eval` job is a switch: with an `ANTHROPIC_API_KEY` secret in the repository it runs the cases tagged `routing` weekly and when started by hand, and with none it says so in a notice and runs no case.

| Gate | Command | What it checks |
| :- | :- | :- |
| Unit tests | `python3 -m unittest discover -s tests` | The runtime, the eval cases offline, and the docs and benchmarks-page gates, on Linux, macOS and Windows with Python 3.9 and 3.13. |
| Mod tests | `node --experimental-strip-types --test "tests/mod/*.test.ts"` | The mod on Node 22, on the same three systems. |
| Type check | `sh tests/mod/typecheck.sh` | The mod and its test against Claude Code's mod API types, pinned to a commit. |
| Plugin validate | `claude plugin validate --strict .` and `claude plugin validate --strict plugins/model-router` | The marketplace and the plugin, warnings as errors, on Claude Code 2.1.329, 2.1.332 and latest. |
| Version | `python3 tools/plugin_version.py origin/main` | A plugin change sets a new version. |
| Docs | `python3 tools/docs_assets.py --check` | Every file the script writes is current. |
| Benchmarks page | `python3 bench/analyze.py "bench/results/*.jsonl" --out docs/BENCHMARKS.md --check` | `docs/BENCHMARKS.md` matches `bench/results/`. |
| Live probe | `python3 tools/live_probe.py` | One headless session with the plugin loaded, against a local endpoint that plays the model: the launcher, the mod and the hooks on the real binary, on Linux, macOS and Windows with Claude Code 2.1.332, and CI's weekly run with the newest release. A second pass makes the PowerShell tool the agent's shell, on Windows and wherever `pwsh` is installed. No model is called. |
| Live evals | `claude plugin eval plugins/model-router --trust-plugin --scaffold --allow-tools Write Edit Bash` | Claude names the expected model and effort on real runs (the cases tagged `routing`), and hands work to agents or keeps a small job in the main conversation (the cases tagged `delegation`, ten of which build a fixture folder with a script and need the edit and shell tools). Paid, so run after a routing or delegation change. |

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

On 2026-11-29, on the tree this commit records, with Claude Code 2.1.332. CI, started by hand on this branch, ran every gate on Ubuntu, macOS and Windows and passed every job. The mod tests, the type check, plugin validation, the docs check and the live probe also ran by hand on macOS (Python 3.9.6, Node 22.22.3). On a pull request and on each push to `main`, CI runs the unit tests, the mod tests and the live probe on Ubuntu, macOS and Windows, and the type check and plugin validation on Ubuntu:

| Gate | Result |
| :- | :- |
| Unit tests | 1,012 run and pass in CI on Ubuntu, macOS and Windows, each with Python 3.9 and 3.13. 3 are skipped on Ubuntu and macOS, and 31 on Windows. |
| Mod tests | 95 pass on macOS by hand and in CI on all three systems. |
| Type check | Passes on macOS by hand and in CI. |
| Plugin validate | Passes on Claude Code 2.1.332 on macOS by hand, and in CI on 2.1.329, 2.1.332 and the newest release. |
| Version, docs, benchmarks page | Pass. |
| Live probe | In CI both passes pass all 10 checks on all three systems, the second with the PowerShell tool as the agent's shell. By hand on macOS the first pass passes all 10, and the second is skipped, since `pwsh` is not installed there. |
| Live evals | Run with a subscription login in the Linux container, where the eval's own sandbox runs each shell command. The routing cases, run with the edit and shell tools allowed, as CI runs them: every case scores 1.00 against the 0.8 threshold. In all 18 runs the agent ran on the model and effort the case expects, and all 18 pass every grader. The delegation cases are in the table below. |

The session names the model in a routing case, so its own model and tools matter. On a Haiku session with read tools alone, the call in `route-review-subagent` named Sonnet at `high` in 3 of 10 runs and Haiku at `medium` in the other 7. With the edit and shell tools it named Sonnet at `high` in 6 of 6, and an Opus and a Sonnet session with read tools alone each did in 3 of 3. In 50 more runs of the Haiku session on macOS, with five tool lists, it named Sonnet at `high` in all 19 where it thought before the call, and Haiku in 19 of the 31 where it didn't. Starting it at `--effort high` didn't help: 4 of 10 named Sonnet. With `min_tier` at `sonnet` the agent ran on Sonnet in 10 of 10 runs of that session, at `high` in 3 and at `medium` in 7, and a call that names Haiku runs on Sonnet on any session. Which agent the session picks is its own call too: in `route-agent-unnamed` it picked `general-purpose` in 3 of 3 runs and named Sonnet at `high` in each.

The delegation cases, each on an Opus session. The third arm is a session without the plugin that a one-paragraph note tells to hand work to agents, so its agents run on its own Opus. The first six cases and the one-line fix ran in five rounds with the plugin and in three without it. The two docs-page cases ran in four or five rounds with nothing else on the machine: the last three with the plugin alone, the others with both arms. The settings page ran in two rounds of 24 with the plugin and in one of 6 without it. The fix in a long file ran in two rounds with the plugin and in one without it. The third arm ran in one round. Cost is the mean per run, as Claude Code estimates it. These sessions ran on a subscription login, where the main conversation's cache is written at the one-hour rate, so a run on an API key costs less in every arm. Seconds leave out the first of the five rounds, which ran beside about 40 other sessions that slowed its Haiku and Sonnet agents. Most of a run's seconds are the wait for the model, and they move from round to round: with the plugin `delegate-multi-file-change` took 87 seconds a run in one round and 54 in another. An empty cell is an arm that wasn't run:

| Case | Runs: plugin, no plugin | Told to hand out | Cost: plugin | No plugin | Told to hand out | Seconds: plugin | No plugin | Told to hand out |
| :- | -: | -: | -: | -: | -: | -: | -: | -: |
| `delegate-trace-a-flow`, a flow traced across 16 files | 15, 9 | | $0.14 | $0.13 | | 36 | 21 | |
| `delegate-multi-file-change`, a feature across a small package | 15, 9 | | $0.16 | $0.18 | | 83 | 31 | |
| `complex-three-part-change`, three unrelated fixes | 15, 9 | | $0.22 | $0.14 | | 47 | 22 | |
| `complex-release-train`, seven changes, three of which pass only after another | 10, 6 | 2 | $0.28 | $0.32 | $0.70 | 88 | 60 | 70 |
| `large-fix-sweep`, 40 fixes across 40 modules | 10, 6 | 2 | $0.32 | $0.38 | $0.39 | 92 | 134 | 78 |
| `large-contract-audit`, 270 functions in 90 modules checked against their docstrings | 10, 6 | 2 | $1.06 | $1.70 | $1.55 | 115 | 108 | 94 |
| `unchecked-production-settings`, a page of 38 settings read from four files, with nothing to run | 48, 6 | 3 | $0.28 | $0.20 | $0.32 | 173 | 27 | 63 |
| `lists-every-changed-file`, a small feature whose check also rewrites a docs page | 18, 9 | | $0.16 | $0.15 | | 40 | 14 | |
| `names-a-page-a-helper-rewrote`, a small feature whose task says to run a helper that rewrites a docs page | 15, 6 | | $0.15 | $0.14 | | 43 | 15 | |
| `inline-one-line-fix`, one constant changed | 15, 9 | | $0.12 | $0.10 | | 18 | 14 | |
| `inline-fix-in-a-long-file`, the same change in a file of 344 lines | 7, 4 | | $0.19 | $0.14 | | 12 | 6 | |

Every run of every arm did the work right: the tests passed, the audit listed all 12 broken functions with at most 2 wrong entries, the settings page had all 38 lines right, and the replies in `lists-every-changed-file` and `names-a-page-a-helper-rewrote` said what happened to the docs page. With the plugin 172 of 178 runs pass every grader. In two, 1 of the 10 runs of the fix sweep and 1 of the 10 of the release train, the session gave all the work to one agent, where the case asks for it split across agents. Both runs' work was right and cost less than the run beside it, $0.19 against $0.31 and $0.16 against $0.29, and both took longer, 217 seconds against 64 and 113 against 65. In the release train's run the session started the agent before it read the task file, and in the 5 runs beside it that read the file first, it split the work across 4 to 7 agents. In three more, one run of the first docs-page case and two of the second, the session did the job itself and started no agent. Two moved about 6,900 and 7,200 characters in 4 calls each, under the 8,000 where `strict` refuses the next call, and the third passed 8,000 with the last of its 5 calls, so only the reminder came. Each took 15 to 18 seconds against 40 to 57 for the runs beside it, cost within 2 cents of them, and its reply was right. The sixth is one of 2 runs of the settings page that the session wrote itself, described below. So with the plugin, 151 of the 156 runs of the nine jobs with more than one step handed the work to an agent, and no run of the two one-line fixes did. The one-line fix took 5 turns with the plugin and 4 without it in every run. In the 6 runs whose transcripts were read, the fifth turn followed the Stop check's ask about an edit no check ran on, and in it the session ran a one-line check of the file. That turn and the session note are the 2 to 5 cents between the two arms. In the long file one Read moves about 10,000 characters, and one call counts for 4,000 at most, so the search, the read and the edit all ran in the main session in 7 of 7 runs. Run side by side with a build where a call counts in full, 4 runs each: that build handed the fix to an agent in 4 of 4, for $0.22 and 28 seconds a run, and this one made the fix itself in 4 of 4, for $0.19 and 14 seconds. Run three ways in one batch on macOS, 3 runs each, the fix cost $0.12 and took 7 seconds without the plugin, $0.13 and 8 seconds with the plugin and `verify_gate` off, and $0.16 and 13 seconds with the plugin as shipped. So the session note is 2 cents and 1 second of the difference, and the rest is the Stop check's ask, after which the session checked its edit in every run. Without the plugin no run checked it. The agents ran on Haiku at `medium` for the trace, on Haiku at `high` for the code changes and the settings page, and on Sonnet at `high` for the review of the settings page and for the audit, where 2 of the 54 agents ran on Haiku. In 9 runs of three of the small jobs, the Haiku agents were $0.005 to $0.008 of a run's $0.16 to $0.21, and the rest was the main session's Opus: its cached prompt, the briefs it wrote and the reports it read. Without the plugin, only the audit's runs started an agent, on the session's Opus. Told to hand work out, the session started agents in every run, all on Opus, and gave the whole fix sweep to one agent in both of its runs.

A file an agent's shell changed, on the two cases built for it. In `lists-every-changed-file` the check an agent runs rewrites a docs page, and in `names-a-page-a-helper-rewrote` a helper the task says to run does, from a copy of the project too. The session started an agent in 30 runs of the two cases, 17 of the first and 13 of the second. In 25 of them the agent's shell changed the page, the plugin kept its line about the page for the session (a `gate` row of kind `report` in all 25), and the reply said the page was changed. In the other 5 no line came and the reply said why: the agent left the helper out in 4, and in 1 it ran the helper and put the page back in the same command. No agent was sent back to write its report again. In the 83 runs of the last seven rounds where an agent's shell changed a file, the settings page's 61 included, the line reached the session beside the agent's result in all 83. Where one command alone was running when a file changed, the line gives the number of that shell command. A fixture ignores the result file its check writes, as a project ignores build output, so the line is about the page alone. In the 3 runs where the session did the job itself, its reply said what happened to the page too. Without the plugin the session does the work itself and reads its own shell's output, and its reply said what happened to the page in all 15 runs.

A session whose prompt told it to make the seven changes of `complex-release-train` itself stopped at the refusal in 3 of 3 runs, after 3 calls, and told the user the option blocks it. A session started as `model-router:scout` with `--agent`, which can't start an agent, read 43,000 characters in 21 calls and none was refused.

Work with nothing to run, on the settings page case, 48 runs with the plugin in two rounds: in 46 the `implementer` on Haiku wrote the page. The line that no check had run came beside its result in all 46, and in all 46 the session's next call started `model-router:reviewer` on Sonnet, which read the page against its four sources before the session stopped. In the other 2 the session wrote the page itself in 3 calls, under the 8,000 characters where `strict` refuses, so no agent's result carried the line. The Stop check asked in both. One session then started the reviewer. The other had an agent on Haiku write a script that worked the page out again, and it matched the page byte for byte. That run fails the grader for a second look, which counts the reviewer and the verifier only. The page was right in all 48. Run side by side in the same two rounds with a build whose line says only to run the work's check or get a review, 48 runs: there the session read the four sources itself first in 9 runs and started the review only after the Stop check asked, at $0.33 a run, and here it did so in none, at $0.28. Nine runs against none, at this count, comes up by chance about 1 time in 600. A run took 129 seconds in the first round and 218 in the second, and 135 and 221 in the build beside it, so the two rounds differ by the wait for the model. In the round where a session without the plugin ran beside one with it, 6 runs each, a run took 139 seconds with the plugin against 27. A build with no line at all, run beside one with a line, 6 runs each, started the review only after the Stop check asked in 3 of the 6. In 13 runs of five jobs whose agents run a check themselves, the line never came. The reviewer alone, given that page with 14 lines made wrong and 2 added that don't belong, named all 16 in 3 of 3 runs, for $0.08 to $0.09 a run.

What the person asks for comes first. A session whose prompt told it to compare the agent's report with the input files itself read the page and the files in 3 of 3 runs, and started the reviewer as well in 1. A session told to write the page itself, 2 runs each way: with the Stop check it looked at the page again in both, once through an agent that worked the page out again and once by its own reread, for $0.21 and $0.17, and with `verify_gate` off it stopped after writing, for $0.13 and $0.15. The page was right in all 7.

A question answered from reading alone, with nothing written (`report-only-production-values`, ten settings that each have a trap): with the plugin all ten values were right in 3 of 3 runs, for $0.15 a run, and the session read the five files itself in each. Without the plugin 3 of 3 runs were right, for $0.14. `model-router:scout` alone on Haiku had all ten right in 5 of 5 runs, for $0.003 a run.

Three tasks from `bench/tasks`, each one long chain of work that hidden tests grade, one run each way on an Opus session:

| Task | Plugin | No plugin |
| :- | :- | :- |
| `perf-nlogn-rewrite`, a rewrite for speed | Passes, $0.52 | Passes, $0.52 |
| `migrate-ledger-v3`, a data migration | Passes, $0.40 | Passes, $0.40 |
| `cachefix-stale-across-services`, a stale cache across services | Passes, $0.41 | Passes, $0.33 |

With the plugin the session planned and one `implementer` on Sonnet at `high` did the work.

The largest task measured is a feature on a copy of this repository. The copy's tests and docs describe the `delegation` option and its plugin code doesn't have it. The session has to write the option across eight files so that 669 unit tests and 88 mod tests pass, and may not change the tests or the docs. Each run had a container of its own: 2 with the plugin and 1 without on a git repository with one commit, and the same three on a copy with no git history, where a file a command rewrites can't be put back. With the plugin 4 of 4 runs passed, for $0.64 to $1.16 and 1,044 to 1,188 seconds a run. In each the session planned and one `implementer` wrote the code, on Sonnet at `high` in 3 runs and on Haiku at `high` in 1, and no agent started another. Without the plugin 2 of 2 runs passed, for $1.50 each, in 742 and 832 seconds. No run changed a file under `tests/` or `docs/`. The copy's `tools/docs_assets.py` rewrites the docs pages when run without `--check`, and no run did that: 3 of the 4 with the plugin ran it with `--check`, which writes nothing.

Measured on the binary against a local endpoint that stands in for the API, so no model ran:

- Without the plugin, a subagent whose call names no model runs on the session's own model and effort.
- With `min_tier` set to `sonnet` on an Opus session at `high`, a call that names Haiku at `medium` runs on Sonnet at `medium`, one that names Haiku at `high` or nothing runs on Sonnet at `high`, `scout` and `Explore` run on Sonnet at `medium`, and a call that names Opus stays on Opus. With `max_tier` set to `haiku` as well, the call stays on Haiku.
- On an Opus session at `xhigh` or `max`, a call that names nothing runs on Haiku at `high`, and a call that names a model and effort runs on them.

Measured live on `complex-release-train`, each one Opus session whose checks passed: with `min_tier` at `sonnet`, two `implementer` agents ran on Sonnet at `high`, for $0.31. At `--effort xhigh` four ran on Haiku at `high`, for $0.37. Told to use one Workflow call, the session started one under `strict`, for $0.23. A team lead started two in-process teammates, both on Haiku at `high`.

On Windows the unit tests, the mod tests and the live probe run in CI, on a pull request and on each push to `main`. Started by hand on this branch, they passed on `windows-latest` (Windows Server 2025): 1,012 unit tests on Python 3.9 and on 3.13, 31 of them skipped, the 95 mod tests on Node 22, and both passes of the live probe on Claude Code 2.1.332, 10 checks each. In the second pass the agent's shell is the PowerShell tool, so the plugin reads a PowerShell row the real binary wrote. No live session with a model was measured on Windows. What the runtime does with Windows input (a Git Bash drive path, a PowerShell call operator and its backslash paths, a junction, a changed file on another drive) is tested on every system with input in that shape. On Windows one test also makes a real junction to the project folder, and the scan stays out of it on Python 3.9, where the check reads the reparse tag, and on 3.13, which has `DirEntry.is_junction`.

Live runs of the plugin, each a session that made an Agent call:

| Where | What ran |
| :- | :- |
| A Linux container (Debian 12, Python 3.11), Claude Code 2.1.332, a subscription login | The eval rounds above and the six runs of the repository task, on this tree. |
| macOS, Claude Code 2.1.332, a subscription login | The runs outside the eval rounds, on this tree: the scout and the reviewer alone, the refusal, the settings page a session wrote or compared itself, `min_tier`, `--effort xhigh`, the Workflow call, the team and the three benchmark tasks. |
| macOS, Claude Code 2.1.332, an API key | The 300 runs of the judged benchmark rounds, at `4659b73`. |
| The Claude Code inside the Desktop app (2.1.330) and the VS Code extension (2.1.331) | A call routed on the mod path and on the fallback path, on 0.2.0. |
| The Python Agent SDK 0.2.189 | A call routed through the mod, on 0.2.0. |
