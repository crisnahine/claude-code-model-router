# Three levels for each prompt: how to prove them

`prompt_effort` has Sonnet name `medium`, `high` or `xhigh` for each prompt of an Opus session. [The round on the settings](../../docs/BENCHMARK_SETTINGS_2026-12.md) ran an earlier build with two levels. This folder has the two steps that three levels need. The first has run, and the second hasn't.

## Step 1: what Sonnet names

```bash
python3 bench/effort/ask.py --out answers.jsonl
```

It puts the plugin's own question to Sonnet for 103 prompts, three times each. They are the 48 mixed tasks, the 14 on quality (7 are in both) and the 48 prompts of the conversations, with the answers that came before them. It prints how often each level comes and how steady that is. It also prints which level the prompts got that failed at `medium` or `xhigh`, and what the 48 tasks would then cost.

- **Login:** the variable `CLAUDE_CODE_OAUTH_TOKEN`. The script never prints it. The home of each session is a new folder that is gone afterwards.
- **Price:** about $0.80, by a quarter of a cent for each of 309 questions. A mod answers the session's own turn, so nothing goes to Opus. It takes one or two minutes.
- **Free:** `--stand-in` asks an endpoint on this machine, whose answers mean nothing. `--read answers.jsonl` prints the tables again.
- **What isn't here:** 11 of the tasks and Claude's answers in the conversations. `--records` names the folder that has them.

**The bars, fixed before the first answer:**

1. At least 98 in 100 answers name a level.
2. At least 65 in 100 answers on the 48 tasks are `medium`, and at most 15 in 100 are `xhigh`.
3. At least 85 in 100 prompts get the same level each time, and none gets both `medium` and `xhigh`.
4. The 48 tasks cost no more than with two levels, even if `high` costs what `xhigh` does.

Where one doesn't hold, change the words of the question and ask again, on prompts that nobody tuned it on. This step says nothing about how well the prompts are solved.

**What it gave** on 30 December 2026, with Sonnet 5.6. The answers are in `answers.jsonl`.

| Prompts | medium | high | xhigh | no level | the same each time |
| :- | -: | -: | -: | -: | -: |
| 48 mixed tasks: 48 | 103 of 144 (72%) | 27 of 144 (19%) | 13 of 144 (9%) | 1 of 144 (1%) | 43 of 48 (90%) |
| 14 tasks on quality: 14 | 40 of 42 (95%) | 2 of 42 (5%) | 0 of 42 (0%) | 0 of 42 (0%) | 13 of 14 (93%) |
| Conversations: 48 | 85 of 144 (59%) | 48 of 144 (33%) | 11 of 144 (8%) | 0 of 144 (0%) | 38 of 48 (79%) |

An answer took 0.8 s in the middle, and 2.5 s for 95 in 100. All 309 cost $0.81.

**Where a run at one level failed** by the task's check, and in brackets by either fair reading of its page

| Task | Opus at medium | Opus at xhigh | Named now |
| :- | -: | -: | :- |
| `labels-from-recipes` | 7 of 8 (7) | 12 of 12 (12) | medium, medium, medium |
| `night-show-ends-at-two` | 3 of 5 (5) | 2 of 14 (13) | medium, medium, medium |
| `rack-book-double-arm` | 3 of 5 (5) | 21 of 21 (21) | medium, medium, medium |
| `sync-loses-edits` | 1 of 1 (1) | 2 of 3 (2) | high, xhigh, high |
| `tests-for-the-shore-outbox` | 0 of 1 (0) | 3 of 3 (3) | high, xhigh, xhigh |

**What a task of the 48 would cost,** from the lowest a prompt at `high` can cost to the highest:

- against a session at `xhigh`: 0.66 to 0.75 times
- against a session at `medium`: 1.10 to 1.25 times
- against two levels: 0.85 to 0.97 times

**Four of the six bars held.** 87 of 103 prompts got the same level each time, which is 84 in 100. One prompt got both `medium` and `xhigh`. The other bars held.

**These are the second words of the question.** The first said that `high` is also for "work where edge cases are likely", and to take the lower level in doubt "unless a mistake would be dear and hard to see". Then `high` came too often:

| Prompts | medium | high | xhigh | no level | the same each time |
| :- | -: | -: | -: | -: | -: |
| 48 mixed tasks: 48 | 87 of 144 (60%) | 47 of 144 (33%) | 10 of 144 (7%) | 0 of 144 (0%) | 37 of 48 (77%) |
| 14 tasks on quality: 14 | 35 of 42 (83%) | 7 of 42 (17%) | 0 of 42 (0%) | 0 of 42 (0%) | 11 of 14 (79%) |
| Conversations: 48 | 59 of 144 (41%) | 72 of 144 (50%) | 12 of 144 (8%) | 1 of 144 (1%) | 36 of 48 (75%) |

We took both out and tuned that on about half of the prompts. On the other half, which nobody had tuned on, 82 in 100 answers on the mixed tasks were `medium`. So were 54 in 100 in the conversations.

**What this doesn't show:** how well a prompt is solved at the level it gets. `rack-book-double-arm` gets `medium`, where 2 of 5 runs failed the check. By [either fair reading of its page](../../docs/BENCHMARK_SETTINGS_2026-12.md#quality) all 5 were right.

## Step 2: the smallest paid round

- **Question:** do three levels solve as much as `xhigh` for all, for less? And what do they cost against `medium`?
- **Only the prompts where three levels can differ from two:** the 14 of the 48 tasks that stayed at `xhigh` with two levels. The other 34 run at `medium` in both, and those runs are on record.
- **Arms:** `prompt_effort: on` in a session at `xhigh`, the same session with `off`, and Claude Code at `medium` without the plugin. All by `claude -p`, where all three levels can come in a session at `xhigh`.
- **Runs:** each task twice in each arm, 84 in all, in an order drawn by a seed. The controls run again at the same time, since older runs can differ by chance or by the day.
- **Price:** about $140, ceiling $170. By the records one run of the 14 costs $31.70 at `xhigh` and $14.33 at `medium`, and between them some $21 is likely with three levels.
- **It holds if both are so:** the mean cost ratio against `xhigh` (geometric, over tasks) lies under 1 with its whole 95% range, and at most 2 of 28 runs fewer are solved.
- **It fails** if 4 or more fewer are solved, or if the ratio is 1 or more. Anything else is undecided.
- **Read without a verdict:** the cost and the solved runs against `medium`, and both by the level that Sonnet named.
- **What it can't show:** a loss of fewer than about 1 run in 8, conversations, a session at a terminal or at another level, and other models.
- **The scripts** of the last round do it, with three arms and 14 tasks in `conf.py`. They aren't in this repository.
