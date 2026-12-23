<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="SECURITY.md">Security</a> &nbsp;&middot;&nbsp; Next: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a></p>
<!-- End of page head. -->

# Performance

What Model Router costs in time, disk and context. The times and sizes come from `python3 bench/overhead.py`, which needs Node.js 22.15 or later, calls no model and works in throwaway folders. `--json` prints JSON.

Measured on 2026-12-23 at commit `ef505d04`: Apple M3 Pro (11 cores), macOS 27.2.1, Node.js 22.22.3, Claude Code 2.1.357. Each time is the mean of the medians of three runs. Other work shared the machine: the one-minute load was 3.4 to 3.8 as each run began and 3.8 to 4.1 as it ended. A hook's median moved by 7% at most between runs.

## Where the mod runs

The mod runs inside Claude Code and starts no process for a call. Its handlers, timed in Node.js with a stand-in for Claude Code, so without the time Claude Code takes to read settings and files:

| Handler | Median, ms |
| :- | -: |
| `agent.spawn`, as an agent starts | 0.58 |
| `prompt.submit`, at a prompt | 0.77 |
| `tool.call`, at a tool call | 0.003 |
| `turn.step`, at a model request | 0.001 |

Claude Code still starts the settings hooks beside the mod. Each sees that the mod runs and ends at once, after 4.0 ms. An `Agent` call has four of them.

Three things take longer, and the script doesn't time them:

- The mod waits up to two seconds for Claude Code's settings. A source that misses that is read without waiting from then on.
- With `verify_gate` on, the result of an agent's shell command waits until the mod knows which files changed in the Git working copy, and it looks at up to 200 of them. A command Claude Code marks as read-only skips this.
- Under a limit, the mod asks for the summary itself when an agent it holds to another model runs out of room. That request takes the place of Claude Code's own.

The pane reads the agents once a second, only while it is drawn and an agent works.

## Where mods are blocked

Each settings hook starts `sh` and Node.js, which take 27.6 ms with nothing to run. Cold is a session's first hook, and warm is a later one. Each hook reads a transcript of 1 MB.

| Hook | Cold, ms | Warm, ms |
| :- | -: | -: |
| `opened`, at a session's start | 44 | 43 |
| `compacted`, after a compaction | 46 | 46 |
| `switched`, at a change of model | 43 | 43 |
| `prompt`, at each prompt | 50 | 49 |
| `command`, at a typed command or skill | 45 | 45 |
| `agent`, before an `Agent` call | 49 | 48 |
| `skill`, before a `Skill` call | 45 | 45 |
| `answered`, after an `Agent` call | 49 | 48 |
| `workflow`, after a `Workflow` call | 49 | 48 |
| `failed`, after an `Agent` call failed | 42 | 42 |
| `started`, as an agent starts | 44 | 45 |
| `stopped`, as an agent stops | 48 | 49 |
| `stop`, before a turn ends | 46 | 46 |

So an `Agent` call takes 190 ms in all (`agent`, `started`, `stopped`, `answered`), and a turn takes 95 ms more (`prompt`, `stop`). An edit, a read or a shell command starts no hook.

A hook gives up after 6 seconds, and `guard.sh` answers in its place. Without Node.js, `guard.sh` answers alone, in 18 to 24 ms.

## On disk

Sizes after 1,000 calls. After 3,000 none had grown by more than 1%.

| What | Bytes | Kept |
| :- | -: | :- |
| The session's record, in its transcript (mod) | 17,649 | with the transcript |
| One day's counts, in the plugin's store (mod) | 12,812 | 180 days, 100 names a day |
| `sessions/<id>.json` (settings hooks) | 4,571 | 14 days, 100 calls and 100 agents |

[SECURITY.md](SECURITY.md) says what each one holds.

## In context

What Claude reads from the plugin, in characters. Sizes are for an Opus session with no option set, and limits and variables move the delegation note and the table by up to 80. A session starts with the descriptions of the plugin's five agents, 623 characters, and nothing else.

| Text | When | Characters |
| :- | :- | -: |
| Delegation note (mod only) | once the main conversation has moved 100,000 characters itself with no agent started, or 200,000 once it edited a file or ran code; under `strict` again at each further multiple | 1,926, or 1,143 for a session that has the table |
| Table of models | with the first `Agent` or `Workflow` result, and again after a compaction or a change that moves it | 782 |
| Brief sentence | with the first `Agent` result, before any delegation note | 133 |
| Table and brief sentence | at the first prompt, with `delegation` at `off` or in a session that runs as an agent | 905 |
| Start note, read by the agent | as an agent starts | 591 for `general-purpose` (183 with `verify_gate` off), 183 for `Explore` and `Plan`, 81 for others, none for the plugin's own |
| Refusal (`strict`, mod only) | on each call refused after the delegation note | 279 |
| Ask for a check | once for each batch of an agent's unchecked changes, before the turn ends | 862 |
| No check has run | once for each batch, beside the agent's report | 273 |
| Files an agent's shell changed | beside the report | about 230 and the names, eight at most |
| How a model you name runs | on a prompt that names one | 135 to 270, by the session's model and the one named |
| `/model-router:route` | when you type it | 6,777, and 1,081 of policy |

With `routing_mode` at `off`, Claude reads only the descriptions, and `/model-router:route` when you type it.
