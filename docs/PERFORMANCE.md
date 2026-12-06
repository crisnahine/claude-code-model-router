<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="SECURITY.md">Security</a> &nbsp;&middot;&nbsp; Next: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a></p>
<!-- End of page head. -->

# Performance

Times and sizes come from `python3 bench/overhead.py` (`--json` for JSON), which makes no paid call and works in throwaway folders.

Measured on 2026-12-01 with Model Router 0.2.4 at `4e73f385`, on an Apple M3 Pro (11 cores), macOS 27.2.1, Node 22.22.3 and Claude Code 2.1.333, with `delegation` at `off`, and other work light (load average 1.2 to 3.1, read between passes of the first two runs). Each figure in the tables is the mean of the medians of 3 runs of the script, made in turn with Apple's Python 3.9.6 as `python3` and again with Homebrew's Python 3.13.14. Over the 3 runs a row's median moved by at most 1.10 times, and the bare launcher's by at most 1.13 times. `strict` is the default. The timing tables are for `off`, apart from the rows that say `strict`. Version 0.2.3, run twice in turn with 0.2.4 the same day, at `off` and at `strict` (the default of both versions), shows no difference beyond that noise: on 3.9.6 the medians of 0.2.4 are 0.99 to 1.03 times those of 0.2.3 (2 runs each; single runs 0.94 to 1.04) and on 3.13 1.00 to 1.01. The token and dollar figures under Context were measured with Model Router 0.2.2 and `delegation` at `strict`. The Stop check's and the scan's in-process times were measured the same day at the same commit, with 3.9.6 and 3.13.

## Hook time

Warm p50 milliseconds per call (30 calls a run, mean of 3 runs), each through `sh scripts/model-router.sh`:

| Command | 3.9.6 | 3.13 |
| :- | -: | -: |
| Each of the ten settings hooks that were measured | 69 to 72 | 53 to 56 |
| `mod-start`, at the mod's `session.start` and the first main-loop turn after `/clear`, `/resume`, `/branch` or a change of the session's model | 69 | 54 |
| `mod-spawn`, at `agent.spawn` | 71 | 55 |
| `agent-started`, at each agent's start or resume (`SubagentStart`) | not measured yet | not measured yet |
| `mod-usage`, at each subagent turn's `turn.complete` | 69 | 54 |
| `mod-delegate`, at a delegation note or refusal (only with `delegation` at `on` or `strict`; timed at `strict`, the default, 2 runs) | 70 to 71 | 54 |

The `agent-started` hook, which runs as each agent of any type starts or resumes, is not measured yet at these settings, so the tables give it no figure and the sums below leave it out. On 2026-12-05, `bench/overhead.py`, the same file in both trees, ran three times on `main` (Model Router 0.2.7) and three times on the 0.2.8 tree at `8323189e`, taking turns, with Apple's Python 3.9.6, Node 22.22.3 and Claude Code 2.1.337. The one-minute load average, read before each run, was 3.2 to 4.4. The machine was slower in these runs than in the tables' run: the launcher with no router code took 25.60 ms on 0.2.7 and 25.30 ms on 0.2.8 (medians of the three runs' warm p50), against 20.1 to 20.9 ms on 2026-12-01. On 0.2.8, `agent-started` took 86.2, 85.3 and 75.8 ms at warm p50 and 87.1, 85.9 and 86.8 ms at p95 in the three runs. Medians of the three runs' warm p50 in ms, 0.2.7 then 0.2.8: `mod-start` 85.40 and 85.80, `mod-spawn` 87.90 and 87.90, `mod-usage` 85.50 and 85.90, the routing decision in process 1.43 and 1.38, and the 11 hooks 85.10 to 89.30 and 85.10 to 89.40. For each hook at warm p50, 0.2.8 took 0.997 to 1.005 times as long as 0.2.7. Within one version's three runs, a warm p50 moved by up to 1.294 times on both versions, in the mod's `agent.spawn` handler (0.066 to 0.051 ms). Leaving that row out, it moved by up to 1.055 times on 0.2.7 (the launcher alone and `mod-usage`) and up to 1.186 times on 0.2.8 (the routing decision in process). The machine sped up during the third run on 0.2.8: each hook and mod command was 7.4 to 12.9 ms faster in it than in any other run, and the launcher alone, which runs no plugin code, took 22.3 ms against 25.3 to 26.8 ms in the other five runs. That run widens 0.2.8's spreads, and these runs do not show that 0.2.8 is faster. A ratio counts as above its spread when it is above the larger of the two versions' spreads for that figure, and below it when it is under one over that spread. By that rule, applied to the six runs' figures, every row of the launcher, the hooks and the mod is within its spread, warm and cold. The mod's `turn.start` and `turn.step` handlers, at 0.001 ms, are too small to compare.

In single runs, p95 ran 68 to 79 ms on 3.9.6 and 53 to 86 ms on 3.13. The launcher's loop with no router code after it (`sh` and one `python3 -c pass`) takes 20.1 and 20.9 ms. The tables above are for `off`. At `4e73f385`, with `delegation` at `strict`, the default, the ten hooks, `mod-start`, `mod-spawn` and `mod-usage` took the same time as at `off` (0.97 to 1.02 times on 3.9.6, 1.00 on 3.13; 2 runs), within the run-to-run noise. Apple's 3.9.6 writes no bytecode under the launcher's `-I` and ships none for its standard library, so the launcher gives it a private cache in `~/.cache/model-router/pycache`. Once a day a session start drops the bytecode kept for a plugin folder that is gone, so the cache holds one tree for each copy of the plugin still on disk. Without the cache, a hook took about 2.6 times as long in a side-by-side run (162 to 168 ms against 62 to 65 ms, calling `python3 -I model-router.py` directly).

The routing decision itself (`config.load`, `spawn.facts`, `router.decide`) takes about 1.1 ms in process on 3.9.6 and 1.0 ms on 3.13, and the mod's `agent.spawn` handler about 0.05 ms in Node. So nearly all of each figure is starting Python and loading the plugin. After an agent ran a shell command, `agent-stopped` also scans the project's files for ones the shell changed (`gates._changed_on_disk`), and where the report goes back through `SubagentHandback`, `handing-back` makes that scan in its place. An agent is scanned once: a later hook for it scans again only after another shell command, or while one runs in the background. The scan took 30 ms on this repository's 1,702 tracked files with its 10 `.gitignore` rules (macOS, Python 3.9; 24 ms on 3.13). It looks for a `.gitignore` in each folder it walks, tests each folder, and each file that changed, against every rule of the `.gitignore` files above it, and it stops after 20,000 files and folders or 3 seconds. The Stop check (`gates.unverified_edit`) reads the last 1 MiB of the transcript. It runs once per turn and only while an edit has no check after it, and it asks once for each batch of edits. Its in-process time depends on how many calls in that 1 MiB came after the edit and how many paths each holds. On Python 3.9.6, with 3.13 after the slash: about 47 ms / 39 ms for 2,655 Bash and PowerShell calls of 100 to 600 characters (`cd` chains, git, heredoc writes, background jobs), 2,011 of them after the edit and none a check; about 11 ms (3.9.6 only) when every call is older than the edit; and about 254 ms / 177 ms for 2,804 calls of 100 to 250 characters with several paths each, every one after the edit and none a check. The last is a stress case, not a usual turn: it needs about 2,800 shell calls after one edit with no test among them, and each path in a command adds work. Not timed: the mod's settings reads, which wait at most 2 s (`SETTINGS_MS` in `hooks/router.ts`).

No hook runs async, and the mod waits for each answer it routes by. In a session with a person at the prompt, the mod also runs `mod-status` (the status line) after each spawn and each main-loop turn, `mod-check` once at the start, and `mod-end` at a `/clear`, and `/model-router` waits on one `mod-status`. Each starts a process like the commands above, and they weren't timed. With `delegation` at `on` or `strict`, a delegation note, a refusal or the end of the refusals runs `mod-delegate` the same way. The call that brings the note waits on its `mod-delegate`, at most one per call, and no other tool call waits on one. At `off`, none of that runs: the session gets the routing table only. The status refresh and the session check run after the hook that asks for them has returned, so no spawn or turn waits on them, and a spawn during a refresh adds one more refresh, not one each. An agent whose report goes back through `SubagentHandback` adds one `handing-back` to its call. Summed at p50:

| What | Commands | 3.9.6 | 3.13 |
| :- | :- | -: | -: |
| A prompt | `user-prompt`, `stop` | 143 | 110 |
| An `Agent` call through the mod, one subagent turn | `pre-agent`, `mod-spawn`, `post-agent`, `agent-stopped`, `mod-usage` | 350 | 274 |
| An `Agent` call with no mod | `pre-agent`, `post-agent`, `agent-stopped` | 209 | 164 |
| An edit | `post-edit` | 69 | 53 |
| A Workflow call | `post-workflow` | not measured yet | not measured yet |

## State on disk

After 1,000 routed calls through the real hook functions, half the sessions on each path (the first 3.9.6 run; the other runs, on either Python, are within 50 bytes per file, and `ledger.jsonl` is identical):

| File | Bytes | Bounded by |
| :- | -: | :- |
| `ledger.jsonl` | 799,632 | 30 days, trimmed once a day; past 4 MiB, replaced usage rows go, then the older half (about 5,200 calls) |
| `routes.json`, `done.json`, `launched.json` | 185,188, 96,612, 1,600 | 200 sessions, a day idle, 100 records each |
| `allowlist.json`, `edits.json`, `sessions.json` | 5,510, 4,757, 2,902 | 200 sessions. In `edits.json` a session keeps at most 100 file-tool writes, 100 noted agents, 20 scanned agents and 6,000 characters of lines not yet given, 2,338,601 bytes with all 200 sessions full |
| `pending.json` | 800 | 200 sessions, 100 calls each |
| `state.json` | 383 | one entry per model or failed full ID, in a table per provider |
| `briefs.json` | 4,350 to 4,355 in three runs on 2026-12-06 at `53f90229` | 200 sessions, the flags `told`, `table`, `note` and `retable`, the model the last table was built for (`table_for`), the model a delegating session last switched to (`switched`), `leaves-table` once the mod answered the session's start (`mod`), and the time each entry was written |

The script also lowers the caps and runs past them twice. Every file stayed bounded, and `OverheadBench.test_the_overhead_bench_reports_every_hook_and_state_file` holds `ledger.jsonl` and `state.json` to it. A spawn takes one lock per file it writes: 2 through the mod, 3 without it (`SpawnPaths.test_a_spawn_takes_one_lock_per_state_file_it_writes`).

## Context

Characters of plugin text Claude gets. With `delegation` at `strict` or `on`, a session starts with none from Model Router and no tool's description carries any, so what its first request holds is the descriptions of the five agents. Both settings share that prompt prefix.

| Text | When | Characters | Test budget |
| :- | :- | -: | -: |
| The delegation note (`hooks._delegate`, mod only) | with a work call's result, when the main conversation's own calls reach 100,000 characters with no agent started, or 200,000 once one has edited a file or run code, and under `strict` at each multiple; once per session with `on`; never after the first-call table or with `delegation` off | 1,925 with no option set (`strict`, the default), 1,843 with `on`; over 2,160 mixes of `max_tier`, `min_tier`, `CLAUDE_CODE_SUBAGENT_MODEL` and the two effort variables, 1,863 to 1,946 strict and 1,781 to 1,864 on | 1,950 (720 for the table, `Notes`, plus 1,230 for the rest, `Hooks` and `MinTier`) |
| The first-call table (`hooks._unmodded`) | once per session, with the result of the main conversation's first Agent or Workflow call before the delegation note, and once more with the next such result after a model switch that changes it or a compaction (`hooks._retable`) | 781 with no option set; 719 to 802 over the same mixes | 809 (720 for the table plus the Workflow sentence) |
| The table at session start (`hooks.session_start`) | each start, resume, clear and compaction of a session that never gets the delegation note: `delegation` off, the force pin, or a session that runs as an agent | 815 with `delegation` off and no other option set, 653 under the force pin | 820 (`Hooks`) |
| The start note (`hooks.agent_started`) | each agent's start, and again if compaction dropped it, while routing is `auto`; none for the plugin's own agents | 591 for a `general-purpose` agent with `verify_gate` on, 183 for `general-purpose` with it off and for `Explore` and `Plan`, 81 for any other agent | none |
| The sentence that an agent starts from its brief alone (`hooks._TOLD`) | once to a delegating session, after an Agent call's result that is not a fork or a `web-fetch` and carries no other note, or ahead of the first-call table | 133 | none |
| The fallback's note on a call it rewrites (`fallback._note`) | with that call's result, no mod | 84 to 181 | none |
| A redo with no step left (`spawn.redo_note`) | after that call's result | 106 to 118 | none |
| The five agents' descriptions | all session | 623 | 650 |
| A note that the prompt names a model (`hooks.user_prompt`) | on such a prompt | 135 to 139 | none |
| The Stop ask (`gates.unverified_edit`) | once per batch of unchecked edits | 862 for an agent's edits, 516 otherwise | none |
| The line about what an agent's shell changed (`gates._unnamed`) | once, to the main conversation, beside the report of an agent whose shell changed a project file | 281, and the agent's ID and each file's name twice with the number of its command, 8 files at most, 3,101 at the longest | none |
| The line that no check has run on an agent's work (`gates.unchecked_at_return`) | once per batch of an agent's unchecked edits, beside its result | 273 | none |
| The `route` skill's text and its policy output | when it runs | about 5,900 and 1,562 | none |

A delegating session gets the model table with the delegation note, or from the settings hooks with its first Agent or Workflow call before the note, or without the mod with its first edit call (`hooks._unmodded`), so a session that never reaches any of these carries none of it. A session that never gets the note, under `off`, the force pin or as an agent, starts with the table instead. `Notes.test_every_note_is_the_moved_line_the_paragraph_the_table_and_the_brief_sentence` walks mixes of `CLAUDE_CODE_SUBAGENT_MODEL`, the cap and the two effort variables. `MinTier.test_every_note_with_a_floor_stays_within_the_budget` holds the note under a floor. `Hooks.test_the_text_in_context_every_session_stays_within_budget` holds the descriptions. `route`, `models` and `usage` set `disable-model-invocation`, so their descriptions stay out and Claude runs none of them on its own ([skills](https://code.claude.com/docs/en/skills.md#control-who-invokes-a-skill)). With `routing_mode` off there is no note and no Stop ask.
