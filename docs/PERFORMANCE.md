<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="SECURITY.md">Security</a> &nbsp;&middot;&nbsp; Next: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a></p>
<!-- End of page head. -->

# Performance

Times and sizes come from `python3 bench/overhead.py` (`--json` for JSON), which makes no paid call and works in throwaway folders.

Measured on 2026-12-23 at `5b82fdc9`, on an Apple M3 Pro (11 cores), macOS 27.2.1 and Node 24.14.0. Nothing else of ours ran on the machine: the one-minute load average was 1.2 to 1.8 when each run began and 1.2 to 1.8 when it ended. Each hook runs beside a stand-in for Claude Code, a Python process started as `claude` whose ID reaches the hooks as `CLAUDE_PID`, so they read its start time and arguments as in a session. Each figure in the hook-time table and the summed table is the mean of the medians of 3 runs of the script, made in turn with Apple's Python 3.9.6 as `python3` and again with Python 3.13.14. Each was first on `PATH`, so the launcher ran the hooks on it too. Over the 3 runs a row's median moved by at most 1.04 times, and the bare launcher's by at most 1.02 times. `strict` is the default, and the tables are at `strict`.

A hook loads only the modules its handler runs. The Skill hook's module, `skills.py`, loads only in `session-start`, `pre-skill`, `post-edit` and a typed skill's `user-prompt`. SHA-256 comes from Python's own module, so a hook loads OpenSSL only to scan for files an agent's shell changed. Loading the hooks module (`modelrouter.cli`) with its bytecode kept takes 14.3 ms on 3.13.14, against 22.8 ms in 0.2.8.5, and 16.8 ms against 24.5 ms on 3.9.6.

## Hook time

Warm p50 milliseconds per call (30 calls a run, mean of 3 runs), each through `sh scripts/model-router.sh`

| Command | 3.9.6 | 3.13 |
| :- | -: | -: |
| `session-start`, at `SessionStart` | 56 | 42 |
| `user-prompt`, at each prompt (`UserPromptSubmit`) | 57 | 41 |
| `pre-agent`, before an `Agent` call | 59 | 44 |
| `pre-skill`, before a `Skill` call | 60 | 45 |
| `post-agent`, after an `Agent` call | 59 | 44 |
| `post-workflow`, after a `Workflow` call | 52 | 36 |
| `post-edit`, after an edit | 57 | 42 |
| `agent-failed`, after an `Agent` call fails | 56 | 41 |
| `agent-started`, at each agent's start or resume (`SubagentStart`) | 51 | 36 |
| `agent-stopped`, at each agent's stop (`SubagentStop`) | 56 | 41 |
| `handing-back`, before a `SubagentHandback` call | 56 | 41 |
| `stop`, at `Stop` | 56 | 41 |
| `model-switch`, at a switch of the session's model (`PostModelSwitch`) | 59 | 43 |
| `mod-start`, at the mod's `session.start` and the first main-loop turn after `/clear`, `/resume`, `/branch` or a change of the session's model | 60 | 45 |
| `mod-spawn`, at `agent.spawn` | 59 | 43 |
| `mod-usage`, at each subagent turn's `turn.complete` | 53 | 38 |

Against 0.2.8.5, each hook's change in milliseconds, as the median of paired differences (0.2.9 less 0.2.8.5). The two launchers ran in turn, call by call, on the same load, 20 pairs per hook in each of 3 runs. In each run both gave the same first answer:

| Command | 3.9.6 | 3.13 |
| :- | -: | -: |
| `session-start` | -10.9 | -13.0 |
| `user-prompt` | -6.7 | -8.5 |
| `pre-agent` | -6.9 | -8.3 |
| `pre-skill` | -7.2 | -9.7 |
| `post-agent` | -7.0 | -9.1 |
| `post-workflow` | -11.7 | -12.7 |
| `post-edit` | -9.7 | -11.6 |
| `agent-failed` | -7.2 | -8.6 |
| `agent-started` | -11.7 | -13.0 |
| `agent-stopped` | -10.3 | -12.2 |
| `handing-back` | -10.3 | -12.2 |
| `stop` | -10.3 | -12.3 |
| `model-switch` | -6.4 | -8.3 |
| `mod-start` | -5.5 | -6.2 |
| `mod-spawn` | -7.2 | -8.5 |
| `mod-usage` | -10.0 | -11.3 |
| `pre-skill`, 50 start skills | -6.4 | -8.4 |

Every hook is faster than in 0.2.8.5. On Python 3.15.2 the change was -5.5 to -11.8 ms. `mod-start` gains least. It reads the Claude Code process's start time, which loads Python's `ctypes` on macOS. Of the wider setups tried, one gains nothing on 3.9.6: `max_tier` with many plugins from marketplaces in local folders, whose files the Skill hook reads. With 40 such plugins, `pre-skill` for one of their skills changed by +0.7 ms on 3.9.6 and -3.8 ms on 3.13, over 20 pairs.

`post-agent`, `post-edit`, `agent-stopped`, `handing-back` and `stop` load the Stop check's command reader. It compiles each pattern the first time a command needs it, so loading it takes about 2.0 ms on 3.9.6 and 2.9 ms on 3.13. A command's p95, averaged over the 3 runs, ran 52 to 62 ms on 3.9.6 and 37 to 46 ms on 3.13. The highest p95 in any one run was 66 ms and 46 ms. The launcher's loop with no router code after it (`sh` and one `python3 -I -c pass`) takes 19.9 ms on 3.13 at p50 and 20.5 ms at p95. Apple's 3.9.6 writes no bytecode under the launcher's `-I` and ships none for its standard library. So each of its starts compiles the modules Python loads before any router code, and `-I` made a start about 12 ms slower at p50 than `python3 -c pass` in side-by-side runs. For the modules loaded after that, the launcher gives it a private cache in `~/.cache/model-router/pycache`. Once a day a session start drops the bytecode kept for a plugin folder that is gone, so the cache holds one tree for each copy of the plugin still on disk. Without the cache, a hook took about 2.6 times as long in a side-by-side run on 2026-12-01 (162 to 168 ms against 62 to 65 ms, calling `python3 -I model-router.py` directly).

The routing decision itself (`config.load`, `spawn.facts`, `router.decide`), timed inside a hook run as each hook runs it, takes about 1.4 ms in process on 3.9.6 and 1.1 ms on 3.13. The mod's `agent.spawn` handler takes under 0.1 ms in Node, and its `turn.start` and `turn.step` handlers 0.001 ms. So nearly all of each figure is starting Python and loading the plugin. After an agent ran a shell command, `agent-stopped` also scans the project's files for ones the shell changed (`gates._changed_on_disk`), and where the report goes back through `SubagentHandback`, `handing-back` makes that scan in its place. An agent is scanned once: a later hook for it scans again only after another shell command, or while one runs in the background. Its time on a `git archive` copy of this repository is the `agent-stopped scan` row of `bench/overhead.py`. For the copy's 8,514 records it took 70 ms at p50 on 3.9.6 and 58 ms on 3.13. The row's label counts the records the scan returns: one for each file, and one for each folder that holds no file of its own. It looks for a `.gitignore` in each folder it walks, tests each folder, and each file that changed, against every rule of the `.gitignore` files above it, and it stops after 20,000 files and folders or 3 seconds. The Stop check (`gates.unverified_edit`) reads the last 4 MiB of the transcript. It runs once per turn and only while an edit has no check after it, and it asks once for each batch of edits. Its in-process time depends on how many calls in that 4 MiB came after the edit and how many paths each holds. Measured on 2026-12-14 on Python 3.9.6, then 3.13 after the slash, at commit `c4148043` and a one-minute load of 4.6 to 5.0 (best of 3 runs, repeated once, the two within 0.01 s). About 1.4 s / 1.1 s for the 6,200 or so real Bash calls of 100 to 600 characters that fit in the 4 MiB it reads. They come from Claude Code sessions (`cd` chains, git, heredoc writes, background jobs), every one after the edit and none a check. About 1.15 s / 0.9 s for the 7,300 or so calls of 100 to 250 characters that fit with three or more paths each, the same way. About 40 ms / 25 ms for either when every call is older than the edit, with the rows parsed on each run. The first two are stress cases, not a usual turn: each needs 6,000 to 7,000 shell calls after one edit with no test among them, and each path in a command adds work. A hook run stops reading after 2 seconds and asks (`gates._RUN_SECONDS`), so a slower machine reads fewer of them. Neither stress case reaches that limit on this machine, though a slower or busier one can. Not timed: the mod's settings reads, which wait at most 2 s (`SETTINGS_MS` in `hooks/router.ts`), and Claude Code's own store behind `$.state`, which the script keeps in memory.

No hook runs async, and the mod waits for each answer it routes by. A subagent request the step guard moves, where a model list or variable is set, waits on one `mod-hold` per agent and model. That took 76 to 80 ms, the mean of 15 calls in each of four sessions on Claude Code 2.1.354 and 2.1.355. A request inside the limits, or one moved with nothing set, runs none. In a session with a person at the prompt, the mod also runs `mod-status` (the status line) after each spawn and each main-loop turn, `mod-check` once at the start, and `mod-end` at a `/clear`, and `/model-router` waits on one `mod-status`. Each starts a process like the commands above, and they weren't timed. The line under an Agent call and the routing pane draw from those same answers and from Claude Code's own agent list, read every 2 seconds while the pane shows, so they start no process of their own. With `delegation` at `on` or `strict`, a delegation note, a refusal or the end of the refusals runs `mod-delegate` the same way, and the script doesn't time it. The call that brings the note waits on its `mod-delegate`, one ask per call. When that ask gets no answer or a busy lock, the next call that runs asks again, and so can the next turn's start, each for up to 8 seconds. After that second ask the note comes with the call after it, with no ask. An ask, a `mod-start` or a main Agent or Workflow call also waits for a confirm still on its way and its one resend, inside its own 8 seconds. An ask or `mod-start` goes unsent if the confirm is still out then. Calls made at the same time don't wait for each other's asks. With the runtime hanging, the last of 10 calls made at once waited 1.03 of those 8-second limits and one call alone 1.02 (`tests/mod/router.test.ts`, with the limit scaled down). No call or turn start waits more than two, about 16 seconds, plus the settings reads. So a note runs `mod-delegate` once, and 2 times when an ask gets no answer or a busy lock. At `off`, none of that runs: the session gets the routing table only. The status refresh and the session check run after the hook that asks for them has returned, so no spawn or turn waits on them, and a spawn during a refresh adds one more refresh, not one each. An agent whose report goes back through `SubagentHandback` adds one `handing-back` to its call. Summed at p50 from the unrounded means:

| What | Commands | 3.9.6 | 3.13 |
| :- | :- | -: | -: |
| A prompt | `user-prompt`, `stop` | 113 | 82 |
| An `Agent` call through the mod, one subagent turn | `pre-agent`, `mod-spawn`, `post-agent`, `agent-stopped`, `mod-usage` | 286 | 210 |
| An `Agent` call with no mod | `pre-agent`, `post-agent`, `agent-stopped` | 174 | 129 |
| A `Skill` call | `pre-skill` | 60 | 45 |
| An edit | `post-edit` | 57 | 42 |
| A Workflow call | `post-workflow` | 52 | 36 |

A skill the person types reaches `user-prompt` as `UserPromptExpansion`, which the script doesn't send, so the table has no row for it.

## State on disk

After 1,000 routed calls through the real hook functions, half the sessions on each path (the first 3.9.6 run at `5b82fdc9`):

| File | Bytes | Bounded by |
| :- | -: | :- |
| `ledger.jsonl` | 808,192 | 30 days, trimmed once a day; past 4 MiB, replaced usage rows go, then the older half (about 5,000 calls) |
| `routes.json`, `done.json`, `launched.json` | 185,837, 97,281, 1,602 | 200 sessions, a day idle, 100 records each |
| `allowlist.json`, `edits.json`, `sessions.json` | 5,508, 2,401, 2,898 | 200 sessions. In `edits.json` a session keeps at most 100 file-tool writes, 100 noted agents, 20 scanned agents and 6,000 characters of lines not yet given |
| `mods.json` | 2,827 | one record per session and Claude Code process, the 200 newest, dropped at a mod start once its process has ended |
| `pending.json` | 805 | 200 sessions, 100 calls each |
| `switches.json` | 7,246 | 200 sessions, a day idle |
| `state.json` | 383 | one entry per model or failed full ID, in a table per provider |
| `briefs.json` | 4,353 | 200 sessions. The flags `told`, `table`, `note` and `retable`, the model the last table was built for (`table_for`) and the model a delegating session last switched to (`switched`). `leaves-table` once the mod answered the session's start (`mod`). The last delegation note's id and answer (`note_ask`): 142 bytes while a claim waits, 218 when it also names the note given before it, 116 to 200 after a void and 44 to 65 once confirmed. Those sizes are for the mod's 11-character ids. This run sends no note. The time each entry was written. |
| `agent-folders.json` | 1,359 | one record per Claude Code process still running: a session start drops the record of a process that ended |
| `agent-folders-<pid>.json` | 1,646 | a file per running Claude Code process, dropped once its process ended and the file is a minute old |
| `folder-records-<pid>.json` | 244,860 | under a limit only, a file per running Claude Code process, 64 records of at most 500 top folders each, each folder kept once, and 1 MiB. The size is for one process at its caps, with 500 folders in the start folder |
| `transcript-marks-<pid>-<digest>.json` | 140,297 | a file per running process and transcript, and at most 500 subagent transcripts in a file. The size is for one file at its cap |
| `refused-skills-<pid>.json` | 11,162 | kept with no limit set, a file per running process, 64 refused paths each with its time, and the wait of up to 64 files. The size is for one process at its cap of refused paths, with no wait kept |

The script also lowers the caps and runs past them twice. Every file stayed bounded, and `OverheadBench.test_the_overhead_bench_reports_every_hook_and_state_file` holds `ledger.jsonl`, `state.json` and the Skill hook's three rows to it. Those three come from the Skill hook and a session start, driven through `hooks.pre_skill` and `hooks.session_start` with live stand-in processes. A hook reads only its own process's file. Each write of one kind removes the files of processes that ended and keeps the 200 newest. So `folder-records` holds at most 200 MiB, and about 49 MB with 200 processes at the default caps. Reading a process's `folder-records` file at its caps takes about 3 ms on Python 3.15 and 5 ms on 3.9.6, in `session-start` and `post-edit` under a limit. A spawn takes one lock per file it writes: 2 through the mod, 3 without it (`SpawnPaths.test_a_spawn_takes_one_lock_per_state_file_it_writes`).

## Context

Characters of plugin text Claude gets. With `delegation` at `strict` or `on`, a session starts with none from Model Router and no tool's description carries any, so what its first request holds is the descriptions of the five agents. Both settings share that prompt prefix.

| Text | When | Characters | Test budget |
| :- | :- | -: | -: |
| The delegation note (`hooks._delegate`, mod only) | with a work call's result, when the main conversation's own calls reach 100,000 characters with no agent started, or 200,000 once one has edited a file or run code, and under `strict` at each multiple; once per session with `on`; never with `delegation` off; without the table and the Workflow sentence once the session has the table for its model | 1,928 with no option set (`strict`, the default), 1,846 with `on`, and 1,143 and 1,061 without the table; over 2,700 mixes of `max_tier`, `min_tier`, `CLAUDE_CODE_SUBAGENT_MODEL` and the two effort variables, 1,866 to 1,948 strict and 1,784 to 1,866 on | 1,950 (720 for the table, `Notes`, plus 1,230 for the rest, `Hooks` and `MinTier`) |
| The first-call table (`hooks._unmodded`) | once per session, with the result of the main conversation's first Agent or Workflow call before the delegation note, and once more with the next such result after a model switch that changes it or a compaction (`hooks._retable`) | 784 with no option set; 722 to 804 over the same mixes | 809 (720 for the table plus the Workflow sentence) |
| The table at session start (`hooks.session_start`) | each start, resume, clear and compaction of a session that never gets the delegation note: `delegation` off, the force pin, or a session that runs as an agent | 818 with `delegation` off and no other option set, 653 to 670 under the force pin by the model it names | 820 (`Hooks`) |
| The start note (`hooks.agent_started`) | each agent's start, and again if compaction dropped it, while routing is `auto`; none for the plugin's own agents | 591 for a `general-purpose` agent with `verify_gate` on, 183 for `general-purpose` with it off and for `Explore` and `Plan`, 81 for any other agent | none |
| The sentence that an agent starts from its brief alone (`hooks._TOLD`) | once to a delegating session, after an Agent call's result that is not a fork or a `web-fetch` and carries no other note, or ahead of the first-call table | 133 | none |
| The fallback's note on a call it rewrites (`fallback._note`) | with that call's result, no mod | 84 to 296 | none |
| A redo with no step left (`spawn.redo_note`) | after that call's result | 106 to 118 | none |
| The five agents' descriptions | all session | 623 | 650 |
| A note that the prompt names a model (`hooks.user_prompt`) | on such a prompt | 135 to 139 | none |
| The Stop ask (`gates.unverified_edit`) | once per batch of an agent's unchecked edits | 862 | none |
| The line about what an agent's shell changed (`gates._unnamed`) | once, to the main conversation, beside the report of an agent whose shell changed a project file | 281, and the agent's ID and each file's name twice with the number of its command, 8 files at most, 3,101 at the longest with one-digit command numbers and 8 more for each digit beyond that | none |
| The line that no check has run on an agent's work (`gates.unchecked_at_return`) | once per batch of an agent's unchecked edits, beside its result | 273 | none |
| The `route` skill's text with its policy output | when it runs | about 8,000, of which the policy output is 1,659 | none |

A delegating session gets the model table with the delegation note, or from the settings hooks with its first Agent or Workflow call before the note, which then comes without it, or without the mod with its first edit call (`hooks._unmodded`), so a session that never reaches any of these carries none of it. A session that never gets the note, under `off`, the force pin or as an agent, starts with the table instead. `Notes.test_every_note_is_the_moved_line_the_paragraph_the_table_and_the_brief_sentence` walks mixes of `CLAUDE_CODE_SUBAGENT_MODEL`, the cap and the two effort variables. `MinTier.test_every_note_with_a_floor_stays_within_the_budget` holds the note under a floor. `Hooks.test_the_text_in_context_every_session_stays_within_budget` holds the descriptions. `route`, `models` and `usage` set `disable-model-invocation`, so their descriptions stay out and Claude runs none of them on its own ([skills](https://code.claude.com/docs/en/skills.md#control-who-invokes-a-skill)). With `routing_mode` off there is no note and no Stop ask.
