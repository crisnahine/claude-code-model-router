<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="SECURITY.md">Security</a> &nbsp;&middot;&nbsp; Next: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a></p>
<!-- End of page head. -->

# Performance

What Model Router costs in time, disk and context. The times and sizes come from `python3 bench/overhead.py`, which needs Node.js 22.15 or later and Git, calls no model and works in throwaway folders. `--json` prints JSON.

<!-- MEASURE before the release: python3 bench/overhead.py, on a quiet machine. Fill in each cell that says MEASURE, the date, commit, machine and load below, and check the sizes. Then delete this line. -->
Measured on MEASURE at commit `MEASURE`: Apple M3 Pro (11 cores), macOS 27.2.1, Node.js 22.22.3, Claude Code 2.1.357. Each time is the median of 30 runs, and of 200 for the mod's handlers. The one-minute load was MEASURE.

None of these is what a person waits in a real session: Claude Code's own part is left out. Nobody has measured that on this version yet.

## Where the mod runs

The mod runs inside Claude Code, so a call waits for no process of its own. [SECURITY.md](SECURITY.md#what-it-runs) names the few that run beside it.

These are its handlers, timed in Node.js with a stand-in for Claude Code. So they leave out the time Claude Code takes to read settings and files for them, which is most of the wait.

| Handler | Median, ms |
| :- | -: |
| `tool.describe`, for the `Agent` tool, once until a compaction | MEASURE |
| `prompt.submit`, at a prompt of yours | MEASURE |
| `agent.spawn`, as an agent starts | MEASURE |
| `turn.step`, at a request of the main conversation | MEASURE |
| `turn.step`, at a request of an agent under `max_tier` | MEASURE |
| `tool.call`, at a Read of the main conversation | MEASURE |
| `tool.call`, at a shell command of an agent | MEASURE |

Claude Code still starts the settings hooks beside the mod. Each sees that the mod runs and ends at once, after MEASURE ms. An `Agent` call has four of them.

Three things take longer, and the script doesn't time them:

- The mod waits up to two seconds for Claude Code's settings. A source that misses that is read without waiting from then on.
- With `verify_gate` on, the result of an agent's shell command waits until the mod knows which files changed. Claude Code runs five Git commands for that, and the mod looks at up to 200 changed files. A command Claude Code marks as read-only skips this, and so does a session where no agent has worked.
- Under a limit, the mod asks for the summary itself when an agent it holds to another model runs out of room. That request takes the place of Claude Code's own.

The pane reads the agents once a second, only while it is drawn and an agent works.

## Where mods are blocked

Each settings hook starts `sh` and Node.js, which take MEASURE ms with nothing to run. Cold is a session's first hook, and warm is a later one.

| Hook | Cold, ms | Warm, ms |
| :- | -: | -: |
| `opened`, at a session's start | MEASURE | MEASURE |
| `compacted`, after a compaction | MEASURE | MEASURE |
| `switched`, at a change of model | MEASURE | MEASURE |
| `prompt`, at each prompt | MEASURE | MEASURE |
| `command`, at a typed command or skill | MEASURE | MEASURE |
| `agent`, before an `Agent` call | MEASURE | MEASURE |
| `skill`, before a `Skill` call | MEASURE | MEASURE |
| `answered`, after an `Agent` call | MEASURE | MEASURE |
| `workflow`, after a `Workflow` call | MEASURE | MEASURE |
| `failed`, after an `Agent` call failed | MEASURE | MEASURE |
| `started`, as an agent starts | MEASURE | MEASURE |
| `stopped`, as an agent stops | MEASURE | MEASURE |
| `stop`, before a turn ends | MEASURE | MEASURE |

So an `Agent` call takes MEASURE ms in all (`agent`, `started`, `stopped`, `answered`), and a turn takes MEASURE ms more (`prompt`, `stop`). An edit, a read or a shell command starts no hook.

Three hooks read transcripts, so their times grow with those:

- `stopped` reads the agent's, up to 48 MiB. Where the agent's shell changed files, it also reads the last 4 MiB of the conversation's and of up to 20 other agents'.
- `prompt` reads the last 1 MiB of the conversation's, and goes further back only where that doesn't show which guide Claude read, up to 48 MiB.
- `stop`, and the `prompt` that brings a report, read the last 4 MiB of the conversation's while an agent's work is unchecked.

The script times `stopped` and `prompt` on a transcript of 1 MB, and none of the rest.

Node.js gets 6 seconds to answer. After that `guard.sh` answers in its place for `prompt`, `command`, `agent` and `skill`. Without Node.js, `guard.sh` answers alone. The whole hook then takes MEASURE to MEASURE ms, `hook.sh` included.

## On disk

Sizes after 1,000 calls. After 3,000 none had grown by more than 1%.

| What | Bytes | Kept |
| :- | -: | :- |
| The session's record, one copy (mod) | 7,006 | with the transcript |
| One day's counts, in the plugin's store (mod) | 13,598 | 180 days, 100 names a day |
| `sessions/<id>.json` (settings hooks) | 17,786 | 14 days, 100 calls and 100 agents |

Claude Code adds a copy of the record to the transcript once in each turn that changed it, and a transcript only grows. A hundred turns that each start one agent add 479,656 bytes. A session that starts no agent adds little: the record with the guide Claude read, and a copy where a prompt names a model, where the guide changed, where `/model-router` switches the routing, or where the delegation note comes.

[SECURITY.md](SECURITY.md) says what each one holds.

## In context

What Claude reads from the plugin, in characters. Sizes are for an Opus session with no option set. The script prints each of them.

Every session reads the first three, whether it starts an agent or not. They stay the same from request to request, so they are read from the prompt cache.

| Text | When | Characters |
| :- | :- | -: |
| The plugin's five agents: names, descriptions and tools | with the list of agents | 918 |
| The [guide](GLOSSARY.md#the-plugin) for choosing a model | in the `Agent` tool's description. Without the mod, as a note at the first prompt and after a compaction | 1,080, or 996 to 1,112 under `max_tier` |
| The line on scripts | in the `Workflow` tool's description (mod only) | 103 |
| Start note, read by the agent | as an agent starts | 760 for `general-purpose` (183 with `verify_gate` off), 183 for `Explore` and `Plan`, 81 for others, none for the plugin's own |
| Ask for a check | once for each batch of code an agent changed and nothing checked, before the turn ends | 522 |
| No check has passed | once for each batch, beside the agent's report | 135 |
| Files an agent's shell changed | beside the report | about 230 and the names, eight at most |
| Delegation note (mod only) | once in a conversation, with `delegation` at `on`, in a [long turn](ARCHITECTURE.md#what-claude-is-told) | 881 |
| The guide once it changed | at the next prompt after `/model`, a new limit, or `/model-router on` or `off` | 1,238, or 1,270 under `max_tier: opus`, or 168 where none holds any more |
| `/model-router:route` | when you type it | 5,870, and 2,279 of policy |

The guide isn't there [where Claude has nothing to choose](ARCHITECTURE.md#what-claude-is-told), as in a session on Haiku. With `routing_mode` at `off`, Claude reads only the list of agents, and `/model-router:route` when you type it.
