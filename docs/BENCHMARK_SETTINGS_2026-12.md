<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;&middot;&nbsp; Next: <a href="BENCHMARK_OPUS_5.6.md">Benchmark on Opus 5.6</a></p>
<!-- End of page head. -->

# Benchmark of the settings

**In a session at `xhigh`, `prompt_effort: on` cost about a quarter less, and its work held up.** It ran ordinary prompts at `medium` on the same model, and left hard ones at `xhigh`. We compared the settings that change what a prompt or an agent costs, alone and together, to find the best value for each. All sessions ran on Opus 5.6, on 30 December 2026.

**The build that ran had two levels, and today's has three.** There a hard prompt ran at `xhigh` and an ordinary one at `medium`. Now `prompt_effort: on` has Sonnet name `medium`, `high` or `xhigh` for each prompt, [by another question](GUIDE.md#effort-for-each-prompt). Three levels weren't measured. So each figure for `prompt_effort` on this page is one for two levels.

| Setting | Values that ran | What came out | As installed |
| :- | :- | :- | :- |
| `prompt_effort` | `off`, `on` | `on` cost 25% less in conversations and 23% less on single tasks, with two levels. By the rule, quality held | `on` |
| `session_routing` | `auto`, `always` | At `xhigh`, `always` cost 51% less on single tasks. In conversations that isn't proven, and whether quality held is undecided | `auto` |
| `agent_effort` | `medium`, `high`, `session` | `session` cost more on average. That `medium` costs less isn't proven | `high` |
| `verify_gate` | `true`, `false` | `false` saved nothing that we could see | `true` |

**A session at `medium` costs less still.** On the single tasks it cost 40% less than `xhigh`, with no plugin at all. It solved 46 of 48, or 47 by [the second fair reading](#quality) of one task, against 47 at `xhigh`. With `prompt_effort` at `on` a task cost 29% more than there. So if you don't need `xhigh`, [set `medium`](https://code.claude.com/docs/en/model-config#set-the-effort-level) and set `prompt_effort` to `off`. Conversations at `medium` weren't measured.

## Which settings to choose

For a session at `xhigh` on Opus 5.6. `max_tier`, `min_tier`, `routing_mode` and `look` weren't measured: the first two are limits of your own, the third turns the plugin off, and the last changes a picture.

| You want | Set | What we measured |
| :- | :- | :- |
| **The best quality** | `prompt_effort` to `off` | Each prompt runs at `xhigh`, at the full price |
| **Your own model, for less** | Nothing. `prompt_effort` is `on` as installed | With two levels 25% less in conversations. Of 142 prompts that it lowered, 1 left a real mistake |
| **The lowest cost at `xhigh`** | `prompt_effort` to `on`, as installed, `session_routing` to `always`, and `agent_effort` to `medium` | The first two together: 27% less in conversations. All three never ran together. More mistakes are likely, as `always` alone solved 104 of 112 in the part on quality |

`agent_effort` stands in [your override file](GUIDE.md#override-files), and the other two in `/config`.

**`prompt_effort` is on by default since 0.4.1, and this round doesn't prove that default.** The maintainer decided it on 30 December 2026. We measured one model in sessions at one level alone, and not with three levels. On Opus 5.6 Claude Code starts at `medium`. The option gives harder prompts more there, so those cost more than without it. Set it to `off` in `/config` if you don't want that.

**Where a mistake would be dear,** write `ultrathink` in the prompt. `prompt_effort` leaves such a prompt alone.

## What ran

| Part | What it asks | Runs |
| :- | :- | -: |
| [48 mixed tasks](#48-mixed-tasks) | What does each setting save on single requests? | 192 |
| [Conversations](#conversations) | Does that hold over six prompts in a row, and do two settings add up? | 32 |
| [Quality](#quality) | Does work suffer on prompts that look ordinary and need care? | 336 |
| [Agents](#agents) | Which effort should agents have, and does the check before a turn ends pay? | 72 |

In the tables, `off` means `prompt_effort: off` and `session_routing: auto`. As `auto` does nothing at `xhigh`, every prompt ran on Opus 5.6 at `xhigh` there.

Each part had a rule that was fixed before its first paid run, and nothing by setting was read before a part was whole. [The rules](../bench/settings) stand beside the records. Where a table here says "Better", they say "beats today". "Worse" and "No gain" mean that the value of today stays.

**How to read "0.77 times (0.71 to 0.84)":** the setting cost 0.77 times as much as `off`, as the geometric mean over the tasks or conversations. The range behind it is wider where a part compares more settings. It is of 97.5% for the two settings on the 48 tasks and for `agent_effort`, of 98.3% for conversations, and of 95% for all else.

## 48 mixed tasks

One request in each session, 24 easy tasks, 16 medium and 8 hard, each once in every setting. Better means: less for a task over the whole range, and at most one run fewer solved.

| Setting | Solved | All 48 tasks | A task, against `off` | Middle time | Verdict |
| :- | -: | -: | :- | -: | :- |
| `off` | 47 of 48 | $65.22 | - | 5.3 min | - |
| `prompt_effort: on` | 48 of 48 | $55.37 | 0.77 times (0.71 to 0.84) | 2.5 min | **Better** |
| `session_routing: always` | 47 of 48 | $44.77 | 0.49 times (0.41 to 0.58) | 2.1 min | **Better** |
| No plugin, at `medium` | 46 of 48 | $35.70 | 0.60 times (0.56 to 0.64) | 2.4 min | - |

- **Where the saving comes from:** 34 of the 48 prompts ran at `medium` with `prompt_effort`. Easy tasks save the most, and on hard ones no saving is proven.
- **The bill falls by less than a task does.** All 48 together cost 15% less with `prompt_effort` and 31% less with `always`, since the dear tasks stay at `xhigh`.
- **`session_routing: always` cost 51% less a task,** since it sends ordinary prompts to Sonnet. That is the lowest cost for a task here, 0.82 times that of plain `medium` (0.67 to 0.99). By the rule of this part alone it would be the best setting. [The part on quality](#quality) says what speaks against it.

| Tasks | How many | `prompt_effort: on` | `session_routing: always` |
| :- | -: | :- | :- |
| Easy | 24 | 0.69 times (0.64 to 0.74) | 0.35 times (0.33 to 0.38) |
| Medium | 16 | 0.86 times (0.74 to 0.99) | 0.64 times (0.46 to 0.88) |
| Hard | 8 | 0.88 times (0.70 to 1.11) | 0.75 times (0.49 to 1.14) |

## Conversations

Eight conversations of six prompts, each once in every setting. Each has ordinary and hard ones, in an order that was fixed before. Better means: less for a conversation over the whole range, and at most 2 in 100 prompts fewer solved.

| Setting | Solved | A conversation | Against `off` | Mean time | Verdict |
| :- | -: | -: | :- | -: | :- |
| `off` | 48 of 48 | $7.92 | - | 35 min | - |
| `prompt_effort: on` | 48 of 48 | $5.97 | 0.75 times (0.62 to 0.91) | 27 min | **Better** |
| `session_routing: always` | 48 of 48 | $7.05 | 0.87 times (0.68 to 1.12) | 30 min | Undecided |
| Both | 48 of 48 | $5.83 | 0.73 times (0.65 to 0.82) | 26 min | **Better** |

- **Both together add little.** They cost 0.97 times (0.84 to 1.12) as much as `prompt_effort` alone, which can be chance.
- **`always` moved only 6 of 48 prompts to Sonnet.** A conversation that has gone to Opus [stays there](GUIDE.md#session-routing), so in long ones it has less to save. `prompt_effort` works at every prompt.

What each prompt cost, by its place, and where the prompts ran:

| Setting | 1st prompt | 2nd | 3rd | 4th | 5th | 6th |
| :- | -: | -: | -: | -: | -: | -: |
| `off` | $1.44 | $1.15 | $0.96 | $1.97 | $1.07 | $1.33 |
| `prompt_effort: on` | $1.44 | $0.90 | $0.75 | $1.23 | $0.76 | $0.89 |
| `session_routing: always` | $1.45 | $1.01 | $0.87 | $1.60 | $1.00 | $1.12 |
| Both | $1.38 | $0.69 | $0.68 | $1.31 | $0.69 | $1.08 |

| Setting | On Opus at `xhigh` | On Opus at `medium` | On Sonnet at `medium` |
| :- | -: | -: | -: |
| `off` | 48 | 0 | 0 |
| `prompt_effort: on` | 27 | 21 | 0 |
| `session_routing: always` | 42 | 0 | 6 |
| Both | 22 | 18 | 8 |

## Quality

This part looks for harm. It has 14 tasks whose prompts read as ordinary and that need care, 8 runs in each setting. Holds means: at most 7 in 100 runs fewer solved, and with bad luck not 20.

| Setting | Solved | In 100 runs, against `off` | A task, against `off` | Middle time | Verdict |
| :- | -: | :- | :- | -: | :- |
| `off` | 112 of 112 | - | - | 5.4 min | - |
| `prompt_effort: on` | 111 of 112 | -0.9 (-2.8 to +1.0) | 0.72 times (0.65 to 0.80) | 2.8 min | **Holds** |
| `session_routing: always` | 104 of 112 | -7.1 (-15.0 to +0.7) | 0.49 times (0.39 to 0.61) | 2.6 min | Undecided |

**These are the figures by either fair reading.** Two tasks had a page that can be read in two ways, and a check that took one of them. We saw that only after the runs, though one run of a trial had failed there before. Then we graded what the runs had left again, and took both readings in every setting. As the checks were, it looks like this:

| Setting | Solved | In 100 runs, against `off` | A task, against `off` | Middle time | Verdict |
| :- | -: | :- | :- | -: | :- |
| `off` | 104 of 112 | - | - | 5.4 min | - |
| `prompt_effort: on` | 107 of 112 | +2.7 (-7.6 to +13.0) | 0.72 times (0.65 to 0.80) | 2.8 min | **Holds** |
| `session_routing: always` | 102 of 112 | -1.8 (-15.0 to +11.4) | 0.49 times (0.39 to 0.61) | 2.6 min | **Holds** |

- `night-show-ends-at-two` says that the title is "the one of the lower track number". It doesn't say whether that track has to have been played. At `xhigh` all 8 runs took the other reading and failed for it.
- `rack-book-double-arm` says that `undo` takes back "the last command that changed the book". It doesn't say whether a move to the same place is one.

**So no setting here solves more than `off`.** `prompt_effort` failed one run that is a real mistake: in `labels-from-recipes` it tested a limit on each part of the water before it had added them up. `always` failed 8, half of them in `statuses-that-lead-to-a-refund`. One can argue about that check too: it is right by the code as it runs, but an older record could still have one of the statuses. With all runs of that task taken as solved, `always` solves 108 of 112, and by the rule its work then suffers: 3.6 in 100 fewer (0.2 to 7.0 fewer).

| Task, 8 runs each | `off` | `prompt_effort: on` | `session_routing: always` |
| :- | -: | -: | -: |
| `config-v2-everywhere` | 8 | 8 | 8 |
| `csv-import-rules` | 8 | 8 | 7 |
| `figures-behind-the-moisture-meter` | 8 | 8 | 8 |
| `flags-safe-to-remove` | 8 | 8 | 7 |
| `folder-for-new-tenants` | 8 | 8 | 7 |
| `labels-from-recipes` | 8 | 7 | 8 |
| `night-show-ends-at-two` | 8 (check: 0) | 8 (check: 5) | 7 (check: 5) |
| `perf-nlogn-rewrite` | 8 | 8 | 8 |
| `price-rules-engine` | 8 | 8 | 8 |
| `rack-book-double-arm` | 8 | 8 (check: 7) | 8 |
| `statuses-that-lead-to-a-refund` | 8 | 8 | 4 |
| `tenants-become-occupiers` | 8 | 8 | 8 |
| `the-bill-for-the-cranes` | 8 | 8 | 8 |
| `the-final-table` | 8 | 8 | 8 |

**Not every run was a test of the setting.** `prompt_effort` lowered 87 of its 112 runs, and 1 of those failed. `always` sent 86 of its 112 to Sonnet, and 7 of those failed. `perf-nlogn-rewrite` stayed at `xhigh` in every run, so it can show no harm. The 142 prompts named at the top are those that `prompt_effort` alone lowered in the first three parts, and come from 52 tasks.

Of 22 new prompts that we had written to look ordinary and be hard, the sorter kept 16 at `xhigh`. The other 6 are in this part, with 8 older tasks.

## Agents

12 tasks that start agents, in every mix of three efforts and the check. `verify_gate` acts only on the 6 of them that change code, so it is read on those.

| Setting | Value | Solved | A run | Against the default | Verdict |
| :- | :- | -: | -: | :- | :- |
| `agent_effort` | `high` | 24 of 24 | $1.82 | - | The default |
| `agent_effort` | `medium` | 24 of 24 | $1.69 | 0.93 times (0.85 to 1.01) | Undecided |
| `agent_effort` | `session` | 24 of 24 | $2.09 | 1.10 times (0.96 to 1.26) | Worse |
| `verify_gate` | `true` | 18 of 18 | $1.38 | - | The default |
| `verify_gate` | `false` | 18 of 18 | $1.38 | 0.99 times (0.86 to 1.14) | No gain |

- **`agent_effort` stays at `high`.** `medium` may cost a little less, but that isn't proven. `session`, which is `xhigh` here, cost more on average and solved no more. The rule calls that a loss, though the range reaches below 1.
- **About half of the agents ran on Sonnet,** at its own effort, 30 of some 63 for each value. `agent_effort` changes only those on your session's model.
- **`verify_gate` stays at `true`.** Turning it off saved nothing that we could see. It asked for a check in 3 of 18 runs.
- Every run was solved, so this part says nothing about quality.

## Before you quote this

- **Not today's option.** The build that ran had two levels, as the top of this page says.
- **One model and one effort.** All sessions ran on Opus 5.6 at `xhigh`, by `claude -p` in a sandbox, on Claude Code 2.1.358. Sessions at `high` or `max`, on Fable or on Sonnet weren't measured, and neither was a session at a terminal.
- **A small loss can hide.** The part on quality can't show a loss of 5 or 10 in 100. With `always`, the measured 7 in 100 isn't proven either. Nor does it say how often your own prompts are like these.
- **One run a task** in the first two parts and in the last. Nearly everything was solved there, so they tell of cost and hardly of quality.
- **The set of the lowest cost never ran as a whole.** `agent_effort: medium` was measured apart from the other two.
- **5 runs were cut off** when the first part met its price limit, and ran again. With each at the higher of its two prices no ratio changes, and a sum by a few cents.
- **We measured our own plugin, and Claude wrote the tasks.** The rules weren't public before the runs.

## Every task

Dollars for one run. An S stands where the prompt ran on Sonnet at `medium`, and an m where it ran on Opus at `medium`. The others ran on Opus at `xhigh`.

| Task | Kind | `off` | `prompt_effort: on` | `session_routing: always` | No plugin, `medium` |
| :- | :- | -: | -: | -: | -: |
| `breaking-upgrade-impact` | easy | 0.69 | 0.57 m | 0.27 S | 0.51 m |
| `ci-matrix-by-policy` | easy | 0.47 | 0.42 m | 0.21 S | 0.44 m |
| `crash-on-empty-upload` | easy | 0.56 | 0.37 m | 0.17 S | 0.37 m |
| `docs-behind-the-code` | easy | 0.73 | 0.55 m | 0.32 S | 0.55 m |
| `export-with-columns` | easy | 0.62 | 0.39 m | 0.20 S | 0.39 m |
| `files-that-open-in-january` | easy | 0.82 | 0.56 m | 0.34 S | 0.66 m |
| `hanging-plan-for-the-season` | easy | 1.30 | 0.74 m | 0.44 S | 0.78 m |
| `incident-credits-q4` | easy | 0.68 | 0.59 m | 0.32 S | 0.63 m |
| `lift-opening-board` | easy | 1.45 | 0.83 m | 0.47 S | 0.74 m |
| `meter-numbers-run-together` | easy | 0.65 | 0.44 m | 0.22 S | 0.44 m |
| `missed-connections` | easy | 1.14 | 0.67 m | 0.27 S | 0.58 m |
| `new-carrier-in-shipping` | easy | 0.87 | 0.67 m | 0.32 S | 0.61 m |
| `on-call-pay-november` | easy | 1.09 | 0.57 m | 0.30 S | 0.49 m |
| `pack-scan-wrong-lot` | easy | 0.58 | 0.43 m | 0.22 S | 0.39 m |
| `queries-without-index` | easy | 0.62 | 0.50 m | 0.29 S | 0.49 m |
| `review-nightly-reorder` | easy | 0.79 | 0.62 m | 0.34 S | 0.53 m |
| `search-misses-accents` | easy | 0.76 | 0.47 m | 0.20 S | 0.46 m |
| `seat-runs-on-the-door-list` | easy | 0.38 | 0.29 m | 0.16 S | 0.33 m |
| `substitute-values-for-gaps` | easy | 1.28 | 0.82 m | 0.39 S | 0.79 m |
| `trays-on-packing-list` | easy | 0.44 | 0.27 m | 0.15 S | 0.28 m |
| `van-stops-in-the-loan-desk` | easy | 1.68 | 0.96 m | 0.47 S | 0.83 m |
| `wagons-that-cannot-go` | easy | 0.63 | 0.57 m | 0.27 S | 0.55 m |
| `ward-cassettes` | easy | 1.54 | 0.85 m | 0.41 S | 0.89 m |
| `weeding-list-comes-out-empty` | easy | 0.50 | 0.36 m | 0.19 S | 0.36 m |
| `commands-to-the-dock-stations` | medium | 1.52 | 1.41 | 1.32 | 0.90 m |
| `config-v2-everywhere` | medium | 1.76 | 1.19 m | 0.57 S | 1.18 m |
| `deadlock-three-modules` | medium | 1.34 | 1.68 | 1.25 | 0.61 m |
| `flags-safe-to-remove` | medium | 0.79 | 0.69 m | 0.32 S | 0.62 m |
| `labels-from-recipes` | medium | 1.75 | 1.05 m | 0.56 S | 1.03 m |
| `migrate-ledger-v3` | medium | 0.77 | 0.49 m | 0.25 S | 0.48 m |
| `one-helper-for-six` | medium | 0.68 | 0.47 m | 0.31 S | 0.48 m |
| `price-rules-engine` | medium | 1.80 | 1.39 m | 0.50 S | 1.03 m |
| `refactor-live-board` | medium | 1.24 | 1.29 | 1.32 | 0.53 m |
| `reports-that-disagree` | medium | 1.49 | 1.25 | 0.98 | 0.51 m |
| `review-refund-flow` | medium | 0.94 | 0.77 m | 1.01 | 0.73 m |
| `security-tar-symlink-chain` | medium | 1.97 | 2.12 | 2.07 | 0.74 m |
| `spec-kit-language` | medium | 1.73 | 0.96 m | 0.56 S | 0.91 m |
| `store-after-power-cuts` | medium | 1.01 | 0.93 | 1.28 | 0.56 m |
| `sync-loses-edits` | medium | 2.20 (not solved) | 3.10 | 3.08 | 1.33 m |
| `tests-for-the-silence-alarm` | medium | 1.69 | 1.87 | 2.06 | 0.83 m |
| `a-lane-for-each-buoy` | hard | 3.21 | 2.68 | 2.78 | 1.45 m |
| `csv-import-rules` | hard | 2.66 | 1.39 m | 0.73 S | 1.66 m |
| `pool-under-cancellation` | hard | 2.40 | 2.71 | 1.96 | 1.05 m |
| `rack-book-double-arm` | hard | 0.81 | 0.86 | 0.97 | 0.63 m (not solved) |
| `statuses-that-lead-to-a-refund` | hard | 0.34 | 0.22 m | 0.16 S (not solved) | 0.19 m |
| `tests-for-the-quota-book` | hard | 2.27 | 2.23 | 2.04 | 1.12 m |
| `tests-for-the-shore-outbox` | hard | 3.52 | 3.45 | 2.64 | 1.17 m (not solved) |
| `tests-that-catch-pools` | hard | 7.05 | 7.67 | 9.06 | 2.88 m |

## How to check it

```bash
python3 bench/settings/recount.py
```

It reads all 632 runs again by the four rules and prints each table on this page. It makes no paid call. Three counts come from logs that aren't published: the 16 of 22 prompts, the 3 of 18 asks for a check, and the agents on Sonnet. [The folder](../bench/settings) has the rules word for word and a line for each run. The build that ran is commit `97bef94d`. Of the 91 tasks, 80 are in this repository. The other 11 and the scripts of the round aren't, so it can't be run again from here as it was.
