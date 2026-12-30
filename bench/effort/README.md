# Three levels for each prompt: how to prove them

`prompt_effort` has Sonnet name `medium`, `high` or `xhigh` for each prompt of an Opus session. [The round on the settings](../../docs/BENCHMARK_SETTINGS_2026-12.md) ran an earlier build with two levels. This folder has the two steps that three levels still need. Neither has run.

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
