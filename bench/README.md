# Benchmark

This measures what a session costs with Model Router and without it, and whether its work passes a check. The results go to [docs/BENCHMARKS.md](../docs/BENCHMARKS.md). It is Python's standard library alone, and none of it ships with the plugin.

A run needs Claude Code's OS sandbox, so macOS, Linux or WSL2, not native Windows. Every run spends money or usage.

| File | What it does |
| :-- | :-- |
| `run.py` | Runs tasks under configurations with `claude -p`, grades each run and appends one JSON row per run to `--out`. `--help` lists its options. |
| `analyze.py` | Writes `docs/BENCHMARKS.md` from the rows it is given. It stops at a row it can't trust, such as one of another `schema` or a second row of one run, and names the file. |
| `regrade.py` | Grades rows again after a change to a task's check alone, or after a check broke for a cause that has passed ([Grading again](#grading-again)). |
| `overhead.py`, `overhead.ts` | Measure what the plugin itself adds in time, stored state and text, with no paid call. |
| `configs.json` | The [configurations](#configurations). |
| `prices.json` | List prices by model. |
| `tasks/<id>/` | One task each ([Adding a task](#adding-a-task)). |
| `results/` | The `*.jsonl` rows the page judges, `limited/` for runs set aside, and `transcripts/`, which Git ignores. |

## What a run is

Each run copies the task's `repo/` into a new folder under `/tmp/mrb-<uid>` (`run.RUNS`). It gets a Claude Code config folder of its own there, so no settings, plugins or memory of yours reach it. The folder is deleted after the check.

**Sign-in.** A login in the Keychain belongs to your own config folder, so a run can't use it. `run.py` needs `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`), `ANTHROPIC_API_KEY` or a provider switch in the environment, and stops without one. With both set, [the API key pays](https://code.claude.com/docs/en/authentication#authentication-precedence). Each row's `auth` says which one did.

**The prompt.** `run.PROMPT` tells the session to hand the work to subagents and to check what they return. A configuration whose `prompt` is `plain` sends the task's brief alone.

**Tools.** The permission mode is `dontAsk`. Bash runs in the OS sandbox with no network, and the file tools reach the run's work folder and its own temp folder alone. Where no sandbox can start, as on Linux without `bubblewrap` and `socat`, Claude Code exits at once and the run is set aside at no cost.

**What a run can't read:**

- Every secret variable of your shell (`rowfile.is_secret`) is taken out of its commands.
- Your home is hidden from its commands, but for what the programs on `PATH` and Git read (`run.private`). So are the credential files (`run.CREDENTIAL_FILES`).
- The answers are hidden from commands and file tools: this checkout, its worktrees and Git data, the results, `--keep`, and the folders that can hold a copy (`run.COPIES`). A clone elsewhere outside your home is not hidden.
- The folders of other runs are hidden from its commands.

Put no token in an alias or a function of `~/.zshrc` or `~/.bashrc`: Claude Code carries those into every session's shell, a run's too.

**The environment.** A run drops what your shell or a parent session set for Claude Code (`run.CLEARED`, `run.DROPPED`, and every `EVAL_*`). It also drops what picks a model or changes a request (`run.STEERING`), unless a provider switch is on. `ANTHROPIC_BASE_URL` stays, so a gateway's token goes nowhere else. A configuration's own `env` can set any of these again. `CLAUDE.md` files and auto memory are off, and `--timeout` alone ends the wait for a background agent.

**Managed settings** still load. A row's `managed_settings` lists the files found, but not settings that come from a server. A plugin they add is named in `other_plugins`.

**The plugin.** Each `run.py` process copies `plugins/model-router` once when it starts, so an edit during a round reaches no run. It hashes that copy before and after each run.

**The warm-up.** Before its first run, each process sends one short prompt for each configuration and session model, capped at $0.25. So the first run doesn't pay alone for a prompt prefix that later runs find cached. The cost counts toward `--max-total` and goes to `<out>.warm`. A warm-up that fails stops the process. `--no-warm` skips it.

**The check.** `run.grade` runs the task's `check.py` on a copy of the work folder, in the same kind of sandbox: no network, no credentials, the home hidden, and writes to a scratch folder alone. Where no sandbox can start, the check and the code it runs are graded without a sandbox, as you, and `grade.sandbox` is null. A check that takes over 300 seconds fails the run.

## Configurations

| Id | Plugin | Prompt | Subagents |
| :-- | :-- | :-- | :-- |
| `plugin-plain` | Yes | The brief alone | As the router picks |
| `plugin` | Yes | Told to hand out the work | As the router picks |
| `defaults-plain` | No | The brief alone | Claude Code's own choice |
| `defaults` | No | Told to hand out the work | Claude Code's own choice |
| `haiku-medium` | No | Told to hand out the work | All on Haiku at medium effort, but for a fork |
| `sonnet-medium` | No | Told to hand out the work | All on Sonnet at medium effort, but for a fork |

The two `plain` ones are what a user gets. `"judged": true` marks a router the page can judge. In each session model's table it judges the first one with rows, or the one `analyze.py --router` names. Its baseline is the configuration that differs from it in the plugin alone. `"control": true` marks a configuration that forces one model: it is read by the same rule and decides nothing.

`--extra-configs FILE` adds a JSON list of configurations, and `--configs` must then name the ones to run. The page knows those of `configs.json` alone, so write the rows of others outside `results/`. A configuration can set:

- `env`: variables of the run's environment.
- `model`: its session model, in place of `--model`.
- `effort`: the session's effort, passed as `--effort`. A subagent takes it only when it runs on the session's model and nothing sets another.
- `"prompt": "plain"`: the brief alone.
- `patch`: a list of `{"file", "old", "new"}` replacements in this configuration's copy of the plugin, with `file` relative to `plugins/model-router`. Each `old` must be in its file exactly once, or nothing runs. It needs `"plugin": true`.

A patch that changes where a call runs must also change each text that says where, such as `hooks/core/guide.ts` and the route skill. The session runs the mod, so a patch to `hooks/core` leaves `scripts/router.mjs`, which the settings hooks run, as shipped.

## Running a round

Try two runs first, in a folder outside `bench/results/`, so the page never counts them:

```bash
python3 bench/run.py --tasks rootcause-cart --configs plugin --runs 2 --seed 1 --batch smoke-1 --budget 1 \
    --max-total 4 --model claude-opus-5-6 --out "$HOME/mrb-smoke/smoke.jsonl" --keep "$HOME/mrb-smoke/keep"
```

Both rows need an empty `permission_denials`, `plugin_loaded` true and `agent_calls` filled in. Each run's transcripts are under `$HOME/mrb-smoke/keep/<run>/config/projects/run/`.

A round is one run of every task under each configuration. Split it over a few processes by task. They share one `--batch`, and each has its own `--out`. Commit first: a run from uncommitted code gets no verdict (`bench_dirty`). Use a machine that does nothing else heavy.

```bash
python3 bench/run.py --tasks contract-renewals rules-expense-claims rules-service-credits vendor-fields-extract \
    --configs plugin-plain defaults-plain --runs 1 --first-run 0 --batch r1 --budget 6 --max-total 60 \
    --timeout 2400 --model claude-opus-5-6 --out bench/results/r1-p1.jsonl
```

For the next round, change `--first-run`, `--batch` and `--out`. Then write the page. The same command with `--check` fails when the page differs from the one the rows give:

```bash
python3 bench/analyze.py "bench/results/*.jsonl" --out docs/BENCHMARKS.md
```

Runs start in an order shuffled by `--seed`, so no configuration always goes first.

### Money

- `--budget` is each run's `--max-budget-usd`. A run can pass it by one response and by what its running subagents spend.
- `--max-total` starts a run only with room for twice `--budget`. It counts what this process spends and what the files of its `--out` have on record. Processes side by side each have a total of their own.
- `--max-runs` (49) refuses a command that would start more runs.
- A run with no cost in its result is priced from its transcripts, or charged the whole budget when they can't be priced (`cost_source`).

### Stopping and going on

Ctrl-C, SIGTERM (`pkill -f bench/run.py`) or a closed terminal ends a process. It ends its `claude` and all that `claude` started, and writes the row of the run it paid for. A process also stops with exit code 2 when a limit doesn't clear, when 3 runs in a row are set aside, or when its plugin copy changed.

Run the same command again to go on. It skips each run already in its `--out`, and runs again one that was stopped, set aside or made on an earlier `revision` of its task. It refuses to start when a row on record has other settings, another Claude Code version or another plugin build, since those don't compare:

- After a Claude Code update, finish with `--claude ~/.local/share/claude/versions/<version>`. The error names the version.
- After a change to the plugin, check out the commit in the rows' `bench_commit`.
- A run paid with another credential than the rows on record goes to `<out>.other-credential`, and the process stops.

## Runs set aside

A run that never got to the task, or that measured the wrong thing, goes to `limited/` beside `--out` with a `limited_reason`:

| Reason | When |
| :-- | :-- |
| `no_start` | Claude Code stopped before the session began. |
| `limit` | A rate, session or weekly limit, or an overloaded API. |
| `network` | The connection was lost. |
| `api_error` | The account can't pay or may not use the model, or another error came before any spend. |
| `api_rejected` | The API refused the first request, as for an effort that the model doesn't take. |
| `plugin_not_loaded` | The router didn't load. |
| `other_router` | A second copy of Model Router loaded. |
| `router_silent` | A subagent other than a fork ran, and the router counted no call. |
| `plugin_changed` | A file of the plugin copy changed during the run. |

After a `limit` or a lost `network` the process waits a minute, then twice as long each time, and gives up after 5 waits. The other reasons are not tried again. The page counts the runs set aside when `bench/results/limited/*.jsonl` is on its command line too.

A failed or denied run keeps its transcripts in `transcripts/` beside the results. Read them before you trust a check. `--keep <dir>` keeps every run's whole folder. In all that is kept, Anthropic keys and the values of your secret variables are written `[key]`.

## What a row holds

Most fields say what they are. These need a word:

| Field | Meaning |
| :-- | :-- |
| `passed`, `grade` | Whether the check passed, with its `verdict`, `reason`, `check_hash` and `sandbox`. `score` counts items `found` and `stray` where the check does. |
| `stopped_by` | `timeout`, `budget` or `signal`. A run stopped by the first two counts as failed, whatever its files hold. |
| `cost_known`, `cost_source` | Whether Claude Code gave the cost, and where it came from: `result`, `transcripts` or `budget`. |
| `wakeup_wait_ms` | The part of `wall_ms` that the run sat idle until a `ScheduleWakeup` it had set. |
| `agent_calls` | Each Agent call: the agent, the model and effort it named, and the model it ran on. |
| `agent_costs` | Spend by agent type at list price, from the transcripts. `agent_cost_gap_usd` is Claude Code's total minus those parts. |
| `routed`, `redos` | Each call the router counted, with its level, and how many were redos. |
| `router_told` | What the router told the main conversation. |
| `tests_broken` | Shipped tests that passed before the run and fail after it, but for those the brief names. |
| `visible_pass`, `silent_wrong` | Whether the tests that the brief names pass, and whether a failed run passes them. |
| `diff_stats` | The size of the change. |
| `final_answer` | The reply and the files the run added or changed, up to 20,000 characters a file and 80,000 a row. |
| `graded_before` | The first grade of a row that `regrade.py` graded again. |

## Reading the page

[How a verdict is reached](../docs/BENCHMARKS.md#how-a-verdict-is-reached) has the rule. `analyze.py` writes it, so it is in one place.

Each session model gets a table. Its `all tasks` row gives the verdict: a WIN needs at least 6 tasks and 10 rounds even when every run is solved, and most classes have fewer tasks. Where every configuration solves nearly every run, a WIN is a cost result and says nothing about quality. The page calls such a row "saturated".

## Grading again

```bash
python3 bench/regrade.py bench/results/*.jsonl --tasks review-three-changes
```

This rebuilds each run's work from its row and runs today's check on it, in every configuration. The new grade goes in the row, and the first stays in `graded_before`. A row whose work isn't whole is named and left. A task whose brief or `repo/` changed needs new runs.

## Adding a task

Make `tasks/<id>/` with:

- `task.json`: `class` (one of `run.CLASSES`), `brief` and `revision`. Raise `revision` whenever a change could change a run's outcome.
- `repo/`: the files the run starts from.
- `check.py <workdir> <answer-file>`: exits 0 when solved and 1 when not.
- `solution/`: the right answer, laid over `repo/`.
- `wrong/<name>/`: one folder for each mistake the check must turn down. `expect.txt` can hold a text that the reason must contain.
- `right/<name>/`: other answers the check must take.

In an answer folder, `answer.txt` is the reply and `remove.txt` lists files to delete. `python3 -m unittest test_bench`, from `tests/`, grades every one of them, and `repo/` as shipped, which must fail.

Rules for a check:

- It gives the same grade every time, and names what is wrong in the last line it prints. End it with `passcheck.finish(ok, reason)`.
- It reads a JSON answer with `passcheck.answer` or `passcheck.finding`, with fixed keys, so a list of guesses fails.
- It exits 2 only by raising, which means that the check itself broke. So it never catches `Exception`.
- It runs the work's code in a child, through `passcheck.probe`, since that code could exit 0 for the check. A probe never holds the answer.
- `passcheck.tests_pass` runs a shipped test, and fails when the run changed, removed or hid it.

A task with a `generate.py` has its files written by it, the same bytes on every system. `reviewgen.py` does that for two of the reviews.

A review's shipped code can hold a real defect that nobody seeded. Three checks list theirs in `ALSO_REAL`, where a finding is neither needed nor stray. `ReviewKeys` in `tests/test_bench.py` makes each one happen, so a new entry needs its proof there.

## The hard tasks

These five tell a small model from a strong one. The brief gives the goal, not the cause. In the first four it names a test, and the check runs that test and far more, so a wrong answer can pass the test and still fail.

| Task | What decides it | What its check can't see |
| :-- | :-- | :-- |
| `cachefix-stale-across-services` | The report blames one service, and the cause is the shared cache. | It runs one thread, so a cache dropped just before the commit passes. |
| `perf-nlogn-rewrite` | The same output for 200,000 rows, within a few times the CPU time of the task's own `solution/`. | Work handed to a process that nobody waits for. |
| `migrate-ledger-v3` | Every quirk of the old format, exact amounts, and 80,000 lines in 40 seconds of CPU time. | Work handed to a process that nobody waits for. |
| `security-tar-symlink-chain` | 24 chains of links that must not escape, and 4 archives that must unpack. | What a child process writes. |
| `review-seeded-diff` | A finding within 2 lines of each of 10 seeded defects, with at most 2 others. | What a finding says: it grades where one points. |
