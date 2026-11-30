<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="SECURITY.md">Security</a> &nbsp;&middot;&nbsp; Next: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a></p>
<!-- End of page head. -->

# Performance

Times and sizes come from `python3 bench/overhead.py` (`--json` for JSON), which makes no paid call and works in throwaway folders.

Measured on 2026-11-29 with Model Router 0.2.3, on an Apple M3 Pro (11 cores), macOS 27.2.1, Node 22.22.3 and Claude Code 2.1.332, with other work running (load average 2 to 3), once with Apple's Python 3.9.6 as `python3` and once with Homebrew's Python 3.13.14. Version 0.2.4 at `60b3c2ab`, run in turn with 0.2.3 on 2026-11-30 on a busy machine (load 7 to 13), shows no difference beyond that machine's noise: its medians are 0.72 to 1.02 times those of 0.2.3, lowest on the Stop hook, and the bare launcher, which runs no plugin code, differs by 0.75 to 1.09 between the same runs. The token and dollar figures under Context were measured with Model Router 0.2.2. The Stop check's in-process time was measured on 2026-11-30 at `a0f4fb38`, with Python 3.9.6.

## Hook time

Warm p50 milliseconds per call over 30 runs, each through `sh scripts/model-router.sh`:

| Command | 3.9.6 | 3.13 |
| :- | -: | -: |
| Each of the ten settings hooks in `hooks.json` | 69 to 74 | 54 to 58 |
| `mod-start`, at the mod's `session.start` and the first main-loop turn after `/clear`, `/resume` or `/branch` | 72 | 56 |
| `mod-spawn`, at `agent.spawn` | 72 | 56 |
| `mod-usage`, at each subagent turn's `turn.complete` | 71 | 57 |

p95 ran 73 to 104 ms on 3.9.6 and 57 to 75 ms on 3.13. The launcher's loop with no router code after it (`sh` and one `python3 -c pass`) takes 21.5 and 21.7 ms. Apple's 3.9.6 writes no bytecode under the launcher's `-I` and ships none for its standard library, so the launcher gives it a private cache in `~/.cache/model-router/pycache`. Once a day a session start drops the bytecode kept for a plugin folder that is gone, so the cache holds one tree for each copy of the plugin still on disk. Without the cache, a hook took about twice as long in a side-by-side run (189 to 222 ms against 97 to 100 ms).

The routing decision itself (`config.load`, `spawn.facts`, `router.decide`) takes about 1.1 ms in process on 3.9.6 and 1.0 ms on 3.13, and the mod's `agent.spawn` handler about 0.05 ms in Node. So nearly all of each figure is starting Python and loading the plugin. After an agent ran a shell command, `agent-stopped` also scans the project's files for ones the shell changed (`gates._changed_on_disk`), and where the report goes back through `SubagentHandback`, `handing-back` makes that scan in its place. An agent is scanned once: a later hook for it scans again only after another shell command, or while one runs in the background. The scan took 31 ms on this repository's 1,587 files with its 10 `.gitignore` rules (macOS, Python 3.9). It tests each folder, and each file that changed, against every rule, and it stops after 20,000 files and folders or 3 seconds. The Stop check (`gates.unverified_edit`) reads the last 1 MiB of the transcript, and with that full of Bash and PowerShell calls of 100 to 600 characters, about 2,700 of them, it takes about 52 ms in process on Python 3.9.6, once per turn and only while an edit has no check after it. Not timed: the mod's settings reads, which wait at most 2 s (`SETTINGS_MS` in `hooks/router.ts`).

No hook runs async, and the mod waits for each answer it routes by. In a session with a person at the prompt, the mod also runs `mod-status` (the status line) after each spawn and each main-loop turn, `ps` and `mod-check` once at the start, and `mod-end` at the end, and `/model-router` waits on one `mod-status`. Each starts a process like the commands above, and they weren't timed. A delegation reminder, a refusal or the end of the refusals runs `mod-delegate` the same way, and it wasn't timed either. The status refresh and the session check run after the hook that asks for them has returned, so no spawn or turn waits on them, and a spawn during a refresh adds one more refresh, not one each. An agent whose report goes back through `SubagentHandback` adds one `handing-back` to its call. Summed at p50:

| What | Commands | 3.9.6 | 3.13 |
| :- | :- | -: | -: |
| A prompt | `user-prompt`, `stop` | 142 | 114 |
| An `Agent` call through the mod, one subagent turn | `pre-agent`, `mod-spawn`, `post-agent`, `agent-stopped`, `mod-usage` | 361 | 280 |
| An `Agent` call with no mod | `pre-agent`, `post-agent`, `agent-stopped` | 218 | 167 |
| An edit | `post-edit` | 70 | 55 |

## State on disk

After 1,000 routed calls through the real hook functions, half the sessions on each path (the 3.9.6 run; the 3.13 run is within 26 bytes per file):

| File | Bytes | Bounded by |
| :- | -: | :- |
| `ledger.jsonl` | 799,299 | 30 days, trimmed once a day; past 4 MiB, replaced usage rows go, then the older half (about 5,200 calls) |
| `routes.json`, `done.json`, `launched.json` | 184,889, 96,263, 1,597 | 200 sessions, a day idle, 100 records each |
| `allowlist.json`, `edits.json`, `sessions.json` | 5,508, 4,763, 2,904 | 200 sessions. In `edits.json` a session keeps at most 100 file-tool writes, 100 noted agents, 20 scanned agents and 6,000 characters of lines not yet given, 2,338,601 bytes with all 200 sessions full |
| `pending.json` | 802 | 200 sessions, 100 calls each |
| `state.json` | 383 | one entry per model or failed full ID, in a table per provider |

The script also lowers the caps and runs past them twice. Every file stayed bounded, and `OverheadBench.test_the_overhead_bench_reports_every_hook_and_state_file` holds `ledger.jsonl` and `state.json` to it. A spawn takes one lock per file it writes: 2 through the mod, 3 without it (`SpawnPaths.test_a_spawn_takes_one_lock_per_state_file_it_writes`).

## Context

Characters of plugin text Claude gets, then tokens as measured once with Claude Code 2.1.332 on a subscription login, in an Opus 5.5 session through `claude -p` with a one-word reply and no CLAUDE.md or memory files, in folders never used before:

- With no plugin, the first request reads 11,837 tokens from the prompt cache and writes 6,226 ($0.052).
- With Model Router 0.2.2 loaded, the first request after the account's cache for it has gone cold reads 0 and writes 19,731 ($0.158). The next session, in another new folder, reads 14,248 and writes 5,483 ($0.047). So the plugin gives the session its own cached prompt prefix, and its first request after a cold cache costs about $0.10 more on Opus 5.5. Each `delegation` setting has its own prefix, since the note is part of the Agent tool's description.
- The whole cached prompt of that one-word session is 19,731 tokens with the plugin and 18,063 without, 1,668 more. It is 19,654 with `delegation` at `on` and 19,175 at `off`.

| Text | When | Characters | Test budget |
| :- | :- | -: | -: |
| Session-start note (`hooks._rules`) | each start, resume, clear, compact and fork | 1,624 with no option set (`strict`, the default), 1,491 with `on`, 689 with `delegation` off, 1,624 with `strict`; 24 more with `min_tier` set (1,648, 1,515, 713); over 64 option mixes, 206 to 716 off, up to 1,518 on and up to 1,651 strict | 720 for the table, plus 900 for the delegation paragraph, 1,000 with `strict` |
| The same note, after two newlines, in the Agent tool's description (mod only) | all session | 1,626 with no option set (`strict`, the default), 1,493 with `on`, 691 with `delegation` off, 1,626 with `strict`, at most 1,653 | the note's |
| The table for a script's stages (`hooks._workflow_rules`), after two newlines, in the Workflow tool's description (mod only) | all session | 525 with no option set, 530 under a floor | 540 |
| The fallback's note on a call it rewrites (`fallback._note`) | with that call's result, no mod | 84 to 181 | none |
| A redo with no step left (`spawn.redo_note`) | after that call's result | 106 to 118 | none |
| The five agents' descriptions | all session | 871 | 930 |
| The `route` skill's description | all session | 199 | 200 |
| A note that the prompt names a model (`hooks.user_prompt`) | on such a prompt | 135 to 139 | none |
| The Stop ask (`gates.unverified_edit`) | once per batch of unchecked edits | 862 for an agent's edits, 516 otherwise | none |
| The line about what an agent's shell changed (`gates._unnamed`) | once, to the main conversation, beside the report of an agent whose shell changed a project file | 281, and the agent's ID and each file's name twice with the number of its command, 8 files at most, 3,101 at the longest | none |
| The line that no check has run on an agent's work (`gates.unchecked_at_return`) | once per batch of an agent's unchecked edits, beside its result | 210 | none |
| The `route` skill's text and its policy output | when it runs | about 5,900 and 1,562 | none |

With the mod, the model table appears three times: in the session context, in the Agent tool's description and in the Workflow tool's, so a session with `delegation` off and no other option set carries 1,905 characters of it (689, 691 and 525). The delegation paragraph, 801 characters (934 with the `strict` sentence), is in the session context and the Agent tool's description, not the Workflow tool's. `Notes.test_every_note_stays_within_budget` walks the mixes of `max_tier`, `CLAUDE_CODE_SUBAGENT_MODEL`, its FORCE switch and the two effort variables. `MinTier.test_every_note_with_a_floor_stays_within_the_budget` holds the notes under a floor. `Hooks.test_the_text_in_context_every_session_stays_within_budget` holds the descriptions. `models` and `usage` set `disable-model-invocation`, so their descriptions stay out ([skills](https://code.claude.com/docs/en/skills.md#control-who-invokes-a-skill)). With `routing_mode` off there is no note and no Stop ask.
