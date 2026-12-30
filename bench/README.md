# Benchmark

**You can count the newest round again yourself, at no cost:**

<!--block recount-->

```bash
python3 bench/always/recount.py
```

<!--/block-->

It reads <!--f all_runs-->576<!--/f--> recorded runs by the rule that was fixed before the first of them, and prints the verdict. In that round Model Router won against <!--f opus-->Opus 5.6<!--/f--> alone. With `session_routing` at <!--f setting-->`always`<!--/f-->, a task cost <!--f saved-->25% less<!--/f--> on average, and all <!--f tasks-->48<!--/f--> together <!--f saved_all-->16% less<!--/f-->. It solved <!--f solved-->184 of 192<!--/f--> runs, and Opus alone <!--f solved_opus-->184<!--/f-->. Plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->44% less<!--/f--> and solved <!--f solved_sonnet-->181<!--/f-->. Against plain Sonnet the work cost <!--f over_sonnet-->34% more<!--/f--> per task with Model Router, and <!--f over_sonnet_all-->43% more<!--/f--> in dollars. It solved <!--f router_to_sonnet_apart-->1.6 runs in 100 more<!--/f--> (95% range <!--f router_to_sonnet_apart_range-->1.9 in 100 fewer to 5.1 in 100 more<!--/f-->). <!--f ran-->The measured build sorted prompts as this version does. `auto` sorts the same way where it acts.<!--/f--> [Read the whole result][bench].

This folder measures what a session costs with Model Router and without it, and whether its work passes a check. It is Python's standard library alone, and none of it ships with the plugin.

| You want to | Go to | Costs money |
| :-- | :-- | :-- |
| Read the results | [The newest round][bench], and [all rounds](../docs/BENCHMARKS.md) | No |
| Doubt the rule | [Its words][rule], and `always/odds_seen.py`, which counts how often it is wrong | No |
| Look at a task and its check | [The folder of the round][round], in `tasks/` | No |
| Run that round again | [The round at `always`](#the-round-at-always) | At most <!--f spent-->$295<!--/f--> here |
| Measure with tasks or settings of your own | [Running a round](#running-a-round) | Yes, or usage of your plan |
| Bring a new round into the pages | [Renewing the figures](#renewing-the-figures) | No |

A paid run needs Claude Code's OS sandbox, so macOS, Linux or WSL2, not native Windows.

What each file does:

| File | What it does |
| :-- | :-- |
| `run.py` | Runs tasks under configurations with `claude -p`, grades each run and appends one JSON row per run to `--out`. `--help` lists its options. |
| `analyze.py` | Writes `docs/BENCHMARKS.md` from the rows it is given. It stops at a row it can't trust, such as one of another `schema` or a second row of one run, and names the file. |
| `all_rounds.py` | The start of that page: the newest results in words, and the table of all rounds. |
| `regrade.py` | Grades rows again after a change to a task's check alone, or after a check broke for a cause that has passed ([Grading again](#grading-again)). |
| `simulate.py` | Reads made-up studies by the page's rule and counts how often it is wrong. The page names those rates. No paid call. |
| `rowfile.py`, `quality.py` | What the others share: how a results file is written and read, and what a run left beyond its check, such as the tests it broke. |
| `overhead.py`, `overhead.ts` | Measure what the plugin itself adds in time, stored state and text, with no paid call. |
| `configs.json` | The [configurations](#configurations). |
| `prices.json` | List prices by model. |
| `won.json` | What won: a fingerprint of each protected part of the design, and the round that won with it, or `pending`. `python3 tools/won.py` keeps it, and [the strategy](../docs/STRATEGY.md) says why. |
| `headline.json` | Every figure of the newest round of single requests, of the two on work with agents and of the one on settings, that a page quotes ([Renewing the figures](#renewing-the-figures)). |
| `tasks/<id>/` | One task each ([Adding a task](#adding-a-task)). |
| `results/` | Made by a round, none here now: the `*.jsonl` rows the page judges, `limited/` for runs set aside, and `transcripts/`, which Git ignores. |
| `always/` | [The round at `always`](#the-round-at-always) on Opus 5.6, the newest of single requests: its rule, records, scripts and tasks. |
| `settings/` | [The round on settings](#the-round-on-settings), on Opus 5.6 at `xhigh`: its four rules and records. |
| `everyday/` | [The everyday round](#the-everyday-round) on Opus 5.6, the one before: its rule, records, scripts and tasks. |
| `climb/` | [The two hardest tasks of that round](#the-two-hardest-tasks) on stronger settings: its rule and records. |
| `fable/` | [The round in a Fable session](#the-round-in-a-fable-session), on Fable 5.2: its rule, records and scripts. |
| `agents/` | [The round on work with agents](#the-round-on-work-with-agents), in a Fable 5.2 and an Opus 5.6 session: its rule, records and scripts. |
| `late/` | [The test of late answers](#the-test-of-late-answers): its rule, rows, scripts and two of its tasks. |

## Renewing the figures

```bash
python3 tools/headline.py
```

That one command counts the newest round's records by the round's own rule and writes `bench/headline.json`. From it come the charts in light and dark, the figures and tables that stand between marks on the pages, and [docs/BENCHMARKS.md](../docs/BENCHMARKS.md). With `--check` it changes nothing, and fails if a file is out of date, a figure is typed by hand or a sentence no longer holds.

For a new round:

1. Put its `runs.csv`, `RULES.md`, `FROZEN.json`, `rule.py`, `read.py`, `conf.py` and `recount.py` in a folder like `everyday/`. `tools/won.py` stops where no `FROZEN.json` has the commit that the round's page names. The [fields](#the-everyday-round) of `runs.csv` come from `rows/` and `aside/` in the round's results folder. Of the scripts that wrote a `runs.csv` only `agents/publish.py` is here, and it fits that round alone. Give the folder a test like `tests/test_bench_always.py`, which holds the page to what `recount.py` prints and each field of `runs.csv` to the values it may have.
2. Give it a page of its own like [the newest round's][bench], with the same marks, and add it to `PAGES` in `tools/docs_pages.py`. Its name has the model of the sessions and no version of the plugin, such as `docs/BENCHMARK_OPUS_5.6.md`. Where a page has that name already, the day the round ran goes behind it, as in [the first one on Opus 5.6](../docs/BENCHMARK_OPUS_5.6_2026-12-26.md). The page of the round before keeps its name, its figures and the charts it shows. Delete the two `-saving-` charts of that round in `docs/assets`, since only the newest round has its own on the first page.
3. Change `hand` in `bench/headline.json`: the round, its kinds of work, the words for the requests on the first page, and the figures that no record gives. `setting` is the value of `session_routing` that ran, as the round's `RULES.md` has it. `ran` is what every page says of the build that ran. Once the round is on record as won for the sorting that goes out (`python3 tools/won.py --renew <its page>`), that build is no longer an earlier version, and `tests/test_won.py` fails until `ran` says so. Then write: "The measured build sorted prompts as this version does." If the round ran at `always`, add: "`auto` sorts the same way where it acts." `rule_public` is where the rule stood before the first paid run, and since when. `in_short` has short names for requests on the first page, for the sentence on those that no side solved.
4. Add a row for the round before to the table in `bench/all_rounds.py`. Older rounds are typed there by hand.
5. Run the command. It names what still goes to the round before: a link in a line with the new figures, or the command in the main README. It also names each sentence that is no longer true. Rewrite such a sentence on every page, in `bench/all_rounds.py`, and in `hand` of `bench/headline.json`: `round.words.llms` has the line for `site/llms.txt`, and `claims` has each sentence with what it needs, by a name from `facts()` in the tool.
6. Read what is typed by hand, since no check does:
   - on the round's page, all from "Before you quote this" on
   - in [the strategy](../docs/STRATEGY.md#still-open), what is still open
   - in the changelog, all outside the section of the round's version
   - on this page, the first table and the parts on each round's folder
   - on the other pages, the links that `grep -rn BENCHMARK_ README.md docs plugins site` finds
   - in `.gitattributes`, the two lines on `everyday/`, which a new folder needs too

The `loop.py` of a round starts its sessions with `run.py`. Copy one from an older round and take the underscore off seven names: `message_usd`, `transcript_messages`, `stamped`, `uncopyable`, `LIMIT_MESSAGE`, `NETWORK_MESSAGE` and `ACCOUNT_MESSAGE`. `run.py` keeps the old names for the rounds on record.

What `tools/headline.py` asks of a round's `recount.py` depends on the kind of round.

**On work with agents** it runs `recount.py json`, as `agents/recount.py` has it. That prints one JSON object, worked out by the round's own rule, with at least these keys:

| Key | What it holds |
| :-- | :-- |
| `base`, `of`, `least` | The tasks that count for the cost, how many were planned, and the fewest that the rule needs. |
| `whole` | All tasks with a run on every side, those too that never count for the cost. |
| `why` | The reasons why the round isn't won, and empty for one that is. The tool looks for `too few`, `fewer in fable` and `fewer in opus`. |
| `said` | The sentences of the reading by their first word. The first under `VERDICT` goes on the pages. |
| `solved`, `until` | For each side, the runs solved, and the dollars until each task was solved. |
| `costs` | For `fable`, `opus` and `cross`: the `word` of the rule, and `ratio` and `dollars`, each as the mean with its lower and upper limit. `ratio` is null where fewer than two tasks count. |

**On single requests** it reads `runs.csv` by itself and imports `recount.py` for the rule. So that file must give these names, as `always/recount.py` does. Without a `compare` in it, all but `reading` are taken from `rule.py`.

| Name | What it is |
| :-- | :-- |
| `until_solved(usd, solved, plain)` | What a run counts for, where a failed one pays for a run on Opus too. |
| `compare(pairs)` | From two costs for each task, the one to compare with first: `ratio` and `dollars` as above, `all` for the sums, and `word`. |
| `quality(tasks)` | From two lists of solved or not for each task: `worse`, the most that the second side may solve less often, and `word`. |
| `most(hits, of)`, `limits(values)` | The upper limit of a share, and a mean with its two limits. |
| `LESS`, `LEAST`, `WORST`, `_word(pairs)` | The word for a lower cost, the fewest tasks, the most that a side may solve less often, and the word for some pairs alone. |
| `reading()` | The reading as text. Its lines that start with `VERDICT`, `COST`, `QUALITY` or `ALWAYS` go on the round's page. |
| `difference(tasks)`, `MORE` | Only if the rule has them: the difference in solved runs with its limits, and the word for a higher cost. |

The figures of [the round in a Fable session](#the-round-in-a-fable-session) have names that start with `fable`. They come from `fable/runs.csv`, and `hand.fable` names that round. Those of [the round on work with agents](#the-round-on-work-with-agents) start with `agents`. They come from `agents/recount.py`, and `hand.agents` has the round and its words.

## What a run is

Each run copies the task's `repo/` into a new folder under `/tmp/mrb-<uid>` (`run.RUNS`). It gets a Claude Code config folder of its own there, so no settings, plugins or memory of yours reach it. The folder is deleted after the check.

**Sign-in.** A login in the Keychain belongs to your own config folder, so a run can't use it. `run.py` needs `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`), `ANTHROPIC_API_KEY` or a provider switch in the environment, and stops without one. With both set, [the API key pays](https://code.claude.com/docs/en/authentication#authentication-precedence). Each row's `auth` says which one did: `ANTHROPIC_API_KEY`, or `none` for a token or a provider.

**The prompt.** `run.PROMPT` tells the session to hand the work to subagents and to check what they return. A configuration whose `prompt` is `plain` sends the task's brief alone.

**The budget.** Each run has a hard cap on what it spends (`--max-budget-usd`). With that flag, Claude Code tells the main conversation its budget at the start, and what the run has spent after each tool call. An agent is told both from its first tool call on. A session without the flag is told neither, and may spend more freely. Every configuration gets the same lines, so the comparison is fair, but it holds for sessions that know what they cost.

**Tools.** The permission mode is `dontAsk`. Bash runs in the OS sandbox with no network, and the file tools reach the run's work folder and its own temp folder alone. Where no sandbox can start, as on Linux without `bubblewrap` and `socat`, Claude Code exits at once, so the process stops at its warm-up, at no cost.

**What a run can't read:**

- Every secret variable of your shell (`rowfile.is_secret`) is taken out of its commands.
- Your home is hidden from its commands, but for what the programs on `PATH` and Git read (`run.private`). So are the credential files (`run.CREDENTIAL_FILES`).
- The answers are hidden from commands and file tools: this checkout, its worktrees and Git data, the results, `--keep`, and the folders that can hold a copy (`run.COPIES`). A clone elsewhere outside your home is not hidden.
- The folders of other runs, and the round's copy of its tasks beside them, are hidden from its commands.

A run can tell that it is in a benchmark, and of what. Claude Code writes the first 50 closed paths into its context, and this checkout and the results folder are among them. That is so in every configuration.

Put no token in an alias or a function of `~/.zshrc` or `~/.bashrc`: Claude Code carries those into every session's shell, a run's too.

**The environment.** A run drops what your shell or a parent session set for Claude Code (`run.CLEARED`, `run.DROPPED`, and every `EVAL_*`). It also drops what picks a model or changes a request (`run.STEERING`), unless a provider switch is on. `ANTHROPIC_BASE_URL` stays, so a gateway's token goes nowhere else. A configuration's own `env` can set any of these again. `CLAUDE.md` files and auto memory are off, and only `--timeout` or the budget cap cuts short the wait for a background agent.

Where a login token pays, the main conversation's cache lasts an hour (`CLAUDE_CODE_PROMPT_CACHE_TTL`). That is what a subscription gets by itself, but past the plan's limit it would drop to five minutes, in the middle of a round.

**Managed settings** still load. A row's `managed_settings` lists the files found, but not settings that come from a server. A plugin they add is named in `other_plugins`.

**The plugin and the tasks.** Each `run.py` process copies `plugins/model-router` and its tasks once when it starts, so an edit during a round reaches no run and no grade. It hashes the plugin's copy before and after each run.

**The warm-up.** Before its first run, each process sends one short prompt for each configuration and session model, capped at $0.25. So the first run doesn't pay alone for a prompt prefix that later runs find cached. The cost counts toward `--max-total` and goes to `<out>.warm`. A warm-up that fails stops the process, but one that its cap ends has filled the cache and is fine. `--no-warm` skips it.

**The check.** `run.grade` runs the task's `check.py` on a copy of the work folder, in the same kind of sandbox: no network, no credentials, the home hidden, and writes to a scratch folder alone. Where no sandbox can start, the check and the code it runs are graded without a sandbox, as you, and `grade.sandbox` is null. A check that takes over 300 seconds fails the run.

The check has to read its own files, so the sandbox leaves the task's folder open to it, `solution/` too. The code that a run left runs in there with it. So code that looked for the answer beside the check, and used it, would pass. A run can't see where that folder is while it works, and `final_answer` in its row keeps what it wrote. In the published work of [the test of late answers](#the-test-of-late-answers) no run did this. For the everyday round nobody can check it from what is published.

## Configurations

| Id | Plugin | Prompt | Subagents |
| :-- | :-- | :-- | :-- |
| `plugin-plain` | Yes | The brief alone | As the router picks |
| `plugin` | Yes | Told to hand out the work | As the router picks |
| `defaults-plain` | No | The brief alone | Claude Code's own choice |
| `defaults` | No | Told to hand out the work | Claude Code's own choice |
| `haiku-medium` | No | Told to hand out the work | All on Haiku, but for a fork, at medium effort unless a call names another |
| `sonnet-medium` | No | Told to hand out the work | All on Sonnet, but for a fork, at medium effort unless a call names another |

The two `plain` ones get the prompt a user would type. `"judged": true` marks a router the page can judge. In each session model's table it judges the first one with rows, or the one `analyze.py --router` names. Its baseline is the configuration that differs from it in the plugin alone. Without `--router`, another judged one gets its verdicts below the table, if its baseline has rows too. `"control": true` marks a configuration that forces one model: it is read by the same rule and decides nothing.

`--extra-configs FILE` adds a JSON list of configurations, and `--configs` must then name the ones to run. The page knows those of `configs.json` alone, so write the rows of others outside `results/`. A configuration can set:

- `env`: variables of the run's environment.
- `model`: its session model, in place of `--model`.
- `effort`: the session's effort, passed as `--effort`. A subagent takes it only when it runs on the session's model and nothing sets another. With the plugin it then takes `high` at most, unless it is a fork or `agent_effort` in your `model-router.json` is `session`.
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

Run every round on one Claude Code, since the page gives no verdict over two. Pass `--claude ~/.local/share/claude/versions/<version>` each time, and [turn off updates](https://code.claude.com/docs/en/setup.md#disable-auto-updates) until the last round, since an update can delete an older version.

```bash
python3 bench/run.py --tasks contract-renewals rules-expense-claims rules-service-credits vendor-fields-extract \
    --configs plugin-plain defaults-plain --runs 1 --first-run 0 --batch r1 --budget 6 --max-total 60 \
    --timeout 2400 --model claude-opus-5-6 --out bench/results/r1-p1.jsonl
```

For the next round, change `--first-run`, `--batch` and `--out`. Then write the page. The same command with `--check` fails when the page differs from the one the rows give:

```bash
python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out docs/BENCHMARKS.md
```

Runs start in an order shuffled by `--seed`, so no configuration always goes first.

### Money

- `--budget` is each run's `--max-budget-usd`. A run can pass it by one response and by what its running subagents spend.
- `--max-total` starts a run only with room for twice `--budget`. It counts what this process spends and what the files of its `--out` have on record. Processes side by side each have a total of their own.
- `--max-runs` (49) refuses a command that would start more runs.
- A run with no cost in its result is priced from its transcripts, or charged the whole budget when they can't be priced (`cost_source`).

### Stopping and going on

Ctrl-C, SIGTERM (`pkill -f bench/run.py`) or a closed terminal ends a process. It ends its `claude` and all that `claude` started, and writes the row of the run it paid for. A row that a full disk doesn't take is printed whole, to be put in its file by hand. `kill -9` leaves `claude` running, and what that run costs is on no record. A process also stops with exit code 2 when a limit doesn't clear, when 3 runs in a row are set aside, or when its plugin copy changed.

One process at a time writes an `--out`. A second one is refused, by the lock on the empty file `<out>.lock`.

Run the same command again to go on. It skips each run already in its `--out`, and runs again one that was stopped, set aside or made on an earlier `revision` of its task. It refuses to start when a row on record has other settings, another Claude Code version or another plugin build, since those don't compare:

- After a Claude Code update, finish with `--claude ~/.local/share/claude/versions/<version>`. The error names the version.
- After a change to the plugin, check out the commit in the rows' `bench_commit`.
- A run with another `auth` than the rows on record goes to `<out>.other-credential`, and the process stops.

## Runs set aside

A run that never got to the task, or that measured the wrong thing, goes to `limited/` beside `--out` with a `limited_reason`:

| Reason | When |
| :-- | :-- |
| `no_start` | Claude Code stopped before the session began. |
| `limit` | A rate, session or weekly limit, an overloaded API, or another API error that clears on a retry. |
| `network` | The connection was lost. |
| `api_error` | The account can't pay or may not use the model, or another error came before any spend. |
| `api_rejected` | The API refused the first request, as for an effort that the model doesn't take. |
| `no_result` | `claude` crashed or was killed by something other than `run.py`, before it gave a result. |
| `plugin_not_loaded` | The router didn't load. |
| `other_router` | A copy of Model Router loaded that the configuration doesn't have, as managed settings can add one. |
| `router_silent` | A subagent other than a fork ran, and the router counted no call. |
| `plugin_changed` | A file of the plugin copy changed during the run. |

By itself, the time limit sets a run aside only when the main conversation was retrying a failed API request then. Claude Code's stream doesn't show that an agent was.

After a `limit` or a lost `network` the process waits a minute, then twice as long each time, and gives up after 5 waits. The other reasons are not tried again. The page counts the runs set aside, by reason and configuration. The test of the page in the repository reads `limited/` too, so a page that counts such runs needs that folder in the same commit.

A failed or denied run keeps its transcripts in `transcripts/` beside the results. Read them before you trust a check. `--keep <dir>` keeps every run's whole folder. In all that is kept, Anthropic keys and the values of your secret variables are written `[key]`. A value under 8 characters stays, and so does one under 16 that is all letters or all digits.

## What a row holds

Most fields say what they are. These need a word:

| Field | Meaning |
| :-- | :-- |
| `passed`, `grade` | Whether the check passed, with its `verdict`, `reason`, `check_hash` and `sandbox`. `score` counts items `found` and `stray` where the check does. |
| `task_hash` | What the run was asked: a hash of the task's brief and the files in its `repo/`. |
| `stopped_by` | `timeout`, `budget` or `signal`. A run stopped by the first two counts as failed, whatever its files hold. |
| `cost_known`, `cost_source` | Whether Claude Code gave the cost, and where it came from: `result`, `transcripts` or `budget`. |
| `wakeup_wait_ms` | The part of `wall_ms` that the run sat idle until a `ScheduleWakeup` it had set. |
| `agent_calls` | Each Agent call: the agent, the model and effort it named, and the model it ran on. |
| `agent_costs` | Spend by agent type at list price, from the transcripts. `agent_cost_gap_usd` is Claude Code's total minus those parts. |
| `routed`, `redos` | Each call the router counted, with its level, and how many were redos. |
| `router_told` | `work` where the router told the main conversation that nothing had checked an agent's work. |
| `tests_broken` | Shipped tests that passed before the run and fail after it, but for those the brief names. |
| `visible_pass`, `silent_wrong` | Whether the tests that the brief names pass, and whether a failed run passes them. |
| `diff_stats` | The size of the change. |
| `final_answer` | The reply and the files the run added or changed, up to 20,000 characters a file and 160,000 a row. |
| `graded_before` | The first grade of a row that `regrade.py` graded again. |

## Reading the page

[How a verdict is reached](../docs/BENCHMARKS.md#how-a-verdict-is-reached) has the rule. `analyze.py` writes it, so it is in one place.

Each session model gets a table, and its `all tasks` row gives the verdict. Where every run is solved, a WIN needs at least 39 tasks at 4 rounds, 18 at 6, 9 at 8 or 6 at 10. There are 35, and most classes have fewer than 6. So write the page after rounds 4, 6, 8 and 10, and stop at the first that decides.

Where every configuration solves nearly every run, a WIN is a cost result and says nothing about quality. Where `defaults` and `haiku-medium` ran at least 10 times each too, the page calls such a row "saturated".

## Grading again

```bash
python3 bench/regrade.py bench/results/*.jsonl --tasks review-three-changes
```

This rebuilds each run's work from its row and runs today's check on it, in every configuration. The new grade goes in the row, and the first stays in `graded_before`. A row whose work isn't whole is named and left, and so is one that names a file outside its work folder. The end of the output counts the rows that had today's grade already. A file that a round is still writing is refused. A task whose brief or `repo/` changed needs new runs, so its older rows are left by their `task_hash`. A row without one is graded only on its task's current `revision`.

## Adding a task

Make `tasks/<id>/` with:

- `task.json`: `class`, `brief` and `revision`. The class is one of `run.CLASSES`. The tasks of the everyday and always rounds have three more, `build`, `debugging` and `review`, so a copy of one in `tasks/` needs another. Raise `revision` whenever a change could change a run's outcome. A stricter check alone may keep it, once every row on record at that revision was graded again with the new check and kept its result.
- `repo/`: the files the run starts from.
- `check.py <workdir> <answer-file>`: exits 0 when solved and 1 when not.
- `solution/`: the right answer, laid over `repo/`.
- `wrong/<name>/`: one folder for each mistake the check must turn down. Its `expect.txt` holds a text that the reason must contain.
- `right/<name>/`: other answers the check must take.

In an answer folder, `answer.txt` is the reply and `remove.txt` lists files to delete. `python3 -m unittest test_bench`, from `tests/`, grades every one of them, and `repo/` as shipped, which must fail.

While no row of a task is on record, a change to its check needs no new `revision`.

Rules for a check:

- It gives the same grade every time, and names what is wrong in the last line it prints. End it with `passcheck.finish(ok, reason)`.
- It asks for fixed keys in a JSON answer, so a list of guesses fails, and takes a file with a byte order mark. `passcheck.answer` and `passcheck.finding` read an object that way. A check whose answer is a list reads it by itself, with `utf-8-sig`.
- It exits 2 only by raising, which means that the check itself broke. So it never catches `Exception`.
- It runs the work's code in a child, through `passcheck.probe`, since that code could exit 0 for the check. A probe never holds the answer. It writes its result as the last thing and ends with `os._exit(0)`, so nothing that the work prints as it exits can come after it.
- When a check or a shipped test ends, so does what it started, but for a process that took a group of its own.
- `passcheck.tests_pass` runs a shipped test, and fails when the run changed, removed or hid it.
- A review reads its findings with `passcheck.findings` and counts them with `passcheck.match`, from its tables of defects and decoys. A finding counts within 2 lines of a defect.
- `passcheck.changes` names the files that a run changed or added, but for those it may change and those that tools leave, such as `.pytest_cache`.

A row keeps a hash of what graded it (`run.check_hash`). It covers the task's folder but for `wrong/`, `right/`, `task.json` and `generate.py`, and the scripts beside the tasks that checks load. A new file counts by itself. A new script that only writes tasks goes into `run.TASK_WRITERS`, which leaves it out.

A task with a `generate.py` has its files written by it, the same bytes on every system. `reviewgen.py` does that for two of the reviews. Change the generator and run it again, never the files that it writes: `GeneratedTasks` in `tests/test_bench.py` runs each one in a copy and compares.

A review's shipped code can hold a real defect that nobody seeded. Three checks list theirs in `ALSO_REAL`, where a finding is neither needed nor stray. `ReviewKeys` in `tests/test_bench.py` makes each one happen, so a new entry needs its proof there.

## The hard tasks

The first four were built to tell a small model from a strong one. No published round has shown yet that any of the five does. The brief gives the goal, not the cause. In the first four it names a test, and the check runs that test and far more, so a wrong answer can pass the test and still fail.

| Task | What decides it | What its check can't see |
| :-- | :-- | :-- |
| `cachefix-stale-across-services` | The report blames one service, and the cause is the shared cache. | It runs one thread, so a cache dropped just before the commit passes. |
| `perf-nlogn-rewrite` | The same output for 200,000 rows, within 10 seconds of CPU time or a few times what the task's own `solution/` takes. | Work handed to a process that nobody waits for. |
| `migrate-ledger-v3` | Every quirk of the old format, exact amounts, and 80,000 lines in 40 seconds of CPU time. | Work handed to a process that nobody waits for. |
| `security-tar-symlink-chain` | 24 chains of links that must not escape, a link out that was in the folder before, two links that lead to each other, and 4 archives that must unpack. | What a child process writes. |
| `review-seeded-diff` | A finding within 2 lines of each of 10 seeded defects, with at most 2 others. | What a finding says: it grades where one points. |

## The test of late answers

`late/` holds the test behind [docs/LATE_ANSWERS.md](../docs/LATE_ANSWERS.md): ten prompts late in two long conversations, on Sonnet and on Opus. It has a rule and scripts of its own, so `run.py` and `analyze.py` don't read its rows.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. |
| `runs.jsonl` | One row for each of the 40 runs and of the 4 prompts that made the conversations: grade, tokens, cost and time (UTC). Session ids are left out. |
| `replies.jsonl` | What each of the 40 runs answered, and every file it added or changed. |
| `recount.py` | Counts the rows by the rule. With `--grade` it runs each check again on what the run left, which takes a few minutes. Name tasks after it to grade those alone. No paid call. |
| `rule.py`, `read.py` | The rule as code, and the reading of a test that you ran. |
| `run.sh`, `conf.py`, `step.py`, `loop.py`, `bases.py`, `money.py` | The test itself: what runs, in which order, on which copy, and what it may cost. |
| `prove.py`, `fake.py`, `api.py`, `answers.py` | Free proofs of all that, with stand-ins for `claude` and for the API. |
| `FROZEN.json` | The hashes that the rule, the scripts, the tasks and Claude Code had before the first paid run. Every row carries the first three. |
| `tasks/` | The two tasks that aren't in `bench/tasks/`, about 135 KB. The other 15 are there. |

The transcripts aren't published. The scripts differ from the hash in `FROZEN.json` in 4 lines that named folders of one machine. The rule still matches its hash, and so do all briefs, all files that a task starts from and the two checks in `tasks/`. The checks in `bench/tasks/` have changed since. `run.check_hash` also covers more files now, so `--grade` says of every run that its check has changed.

To run it again you need a Mac, Claude Code 2.1.358 in `~/.local/share/claude/versions/`, and a clone whose history has the commit `1c24e3d5`. The proofs can't run inside your home folder, so copy the scripts out of it:

```bash
cp -R bench/late /private/tmp/late
# In /private/tmp/late/conf.py, set REPO to the folder of your clone.
export REAL_OUT="$HOME/mrb-late"
bash /private/tmp/late/run.sh free
```

That proves and freezes everything for nothing, in about half an hour. It ends with the path of the script and the step for the paid test. Run that with `bash`. It takes `CLAUDE_CODE_OAUTH_TOKEN` and cost $16.56 here. Its ceiling is $60. A second run is a test of its own, so give it another `REAL_OUT`.

## The round at `always`

`always/` holds the round of [docs/BENCHMARK_OPUS_5.6.md](../docs/BENCHMARK_OPUS_5.6.md): 48 new requests, each typed plainly into three kinds of session, with `session_routing` at `always`. It has a rule and scripts of its own, so `run.py` and `analyze.py` don't read it, and its tasks stand apart from those in `tasks/`.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. |
| `RULES.blank.md` | The same page before `run.sh free` put the numbers of `conf.py` into it. |
| `runs.csv` | One line for each run, also for one set aside: counts, costs and grades. `usd` is all that the run spent, and `usd_unseen` the part that no transcript shows, such as the plugin's own requests. `reserved` is 1 where a run was cut off and nothing was left to read its price from: there `usd` is the whole amount that was held for it, an upper bound. `own` says what the plugin's requests sorted, and by which word. `load_start` and `load_end` have what a fixed small job took and its CPU time, in seconds. `rules_hash` is the start of the hash of `RULES.md`. |
| `recount.py` | Reads `runs.csv` by the rule and prints the reading, and below it what the page works out beside the rule. No paid call. |
| `rule.py`, `read.py` | The rule as code, and the reading. |
| `odds_seen.py`, `odds.py` | How often the rule is wrong: on studies drawn from the runs of `everyday/`, and on made-up ones. No paid call. |
| `run.sh`, `conf.py`, `step.py`, `loop.py`, `money.py` | The round itself: what runs, in which order, until when, and what it may cost. |
| `prove.py`, `fake.py`, `api.py`, `made/` | Free proofs of all that, with a stand-in for `claude`, one for the API, and made-up tasks. |
| `FROZEN.json` | The hashes that the scripts, the rule, the plugin and the tasks had as the round began. |
| `tasks/` | The tasks: `task.json`, `repo/`, `solution/` and `check.py` as in [Adding a task](#adding-a-task). |

The rule and the plugin still match those hashes. The scripts differ in 9 lines that named folders of one machine, and the tasks in what is left out: the known right and wrong answers that prove each check, and what made the tasks' files (3,737 files, 10 MB).

To run it again you need a Mac, Claude Code 2.1.358 in `~/.local/share/claude/versions/`, and a clone whose history has the commit `246b21d8`. In `conf.py`, put the folder of the clone into `REPO`, and into `BUILD` a folder that this fills with the plugin that ran:

```bash
mkdir -p /tmp/build && git archive 246b21d8 plugins/model-router | tar -x -C /tmp/build --strip-components=1
```

`run.sh free` fills the rule's page itself, so it needs the one with the blanks:

```bash
cp bench/always/RULES.blank.md bench/always/RULES.md
```

Then run `export REAL_OUT=<a new folder>`, and `bash bench/always/run.sh free`. That proves and freezes everything for nothing, and ends with the path of the script and the step for the paid round. Run that with `bash`. It takes `CLAUDE_CODE_OAUTH_TOKEN`.

A new round is a new study. To measure a newer build or other tasks, copy the scripts and the rule to a folder of their own, and change `conf.py` there before the first paid run.

The folders of the published rounds hold some files twice, such as `money.py` and `api.py`. They stay there: the `code_hash` in each `FROZEN.json` covers these files, by their names in that folder. So anybody who puts the changed lines back can still work it out.

## The everyday round

`everyday/` holds the round of [docs/BENCHMARK_OPUS_5.6_2026-12-26.md](../docs/BENCHMARK_OPUS_5.6_2026-12-26.md): 40 everyday requests, each typed plainly into three kinds of session. It has a rule and scripts of its own, so `run.py` and `analyze.py` don't read it, and its tasks stand apart from those in `tasks/`.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. |
| `runs.csv` | One line for each run, also for one set aside: counts, costs and grades. `usd_unseen` is what Claude Code counted and no transcript shows, such as the plugin's own requests. `seconds` is how long the session took, and `started_at` when it began, in UTC. `order` is the order of the three sessions in that turn of the task. `rules_hash` is the hash of `RULES.md` that the run was made under. |
| `recount.py` | Reads `runs.csv` by the rule and prints the reading, and below it what the page works out beside the rule. No paid call. |
| `rule.py`, `read.py`, `sim.py` | The rule as code, the reading, and how often the rule is wrong. |
| `run.sh`, `conf.py`, `step.py`, `loop.py`, `money.py` | The round itself: what runs, in which order, until when, and what it may cost. |
| `prove.py`, `fake.py` | Free proofs of all that, with a stand-in for `claude`. |
| `FROZEN.json` | The hashes that the scripts, the rule, the plugin and the tasks had as the round began. |
| `tasks/` | The 40 tasks: `task.json`, `repo/`, `solution/` and `check.py` as in [Adding a task](#adding-a-task). |

The rule and the plugin still match those hashes. The scripts differ in 4 lines that named folders of one machine, and the tasks in the made-up addresses of `csv-import-rules` and in what is left out. `read.py` adds up the tool calls that Claude Code refused, and stops with a `TypeError` where a run has one, after the verdict and the tasks. `recount.py` hands it their number. Left out are the known right and wrong answers that prove each check, and what made the tasks' files: 6,246 files, 13 MB.

To run it again you need a Mac, Claude Code 2.1.358 in `~/.local/share/claude/versions/`, and a clone whose history has the commit `1c24e3d5`. Put the folder of the clone into `REPO` in `conf.py`. `bash bench/everyday/run.sh free` then proves and freezes everything for nothing. It ends with the path of the script and the step for the paid round. Run that with `bash`. It takes `CLAUDE_CODE_OAUTH_TOKEN` and cost $419 here.

A new round is a new study. Run `export REAL_OUT=<a new folder>` before both commands. To measure a newer build, copy the scripts and the rule to a folder of their own and change these there, before the first paid run:

- `conf.py`: `COMMIT`, and `auto` to `always`, since `auto` does nothing in `claude -p`. For a newer Claude Code also `VERSION`, and the version that `fake.py` prints.
- `loop.py`: name the model with the variable `ANTHROPIC_MODEL` in place of `--model`, which a newer build takes for your pick and then sorts nothing. And store the number of refused calls in `denied`, since `read.py` adds it up.
- `fake.py`: take the model from that variable, and expect `always`.
- `read.py` and `RULES.md`: "at auto" to "at always".
- `sim.py`: in `WORSE`, five and seven tasks in place of three and four. [Its two rows name too much](../docs/BENCHMARK_OPUS_5.6_2026-12-26.md#how-to-check-it). Then put its tables into `RULES.md`.

## The round on settings

`settings/` holds the round of [docs/BENCHMARK_SETTINGS_2026-12.md](../docs/BENCHMARK_SETTINGS_2026-12.md): `prompt_effort`, `session_routing`, `agent_effort` and `verify_gate`, alone and together, in Opus 5.6 sessions at `xhigh`. It has four parts, each with a rule of its own.

| File | What it is |
| :-- | :-- |
| `RULES-tasks.md`, `RULES-conversations.md`, `RULES-quality.md`, `RULES-agents.md` | The rules, word for word as each was fixed before the first paid run of its part. |
| `runs.csv` | One line for each run, also for one set aside. `arm` is the setting: `today` for all as installed, `effort` for `prompt_effort: on`, `routing` for `session_routing: always`. `solved` is what the task's check said. `solved_either` is 1 also where the run is right by the second fair reading of the task's page. `ran_on` has the model and effort of the main conversation. `rules_hash` names the rule that the run was made under: the first 16 digits of the SHA-256 of `RULES.md`, a zero byte, the rule's file and a zero byte. |
| `prompts.csv` | One line for each prompt of the conversations. |
| `recount.py` | Reads both files by the rules and prints every table of the page. No paid call. |

`solved_either` comes from what the runs left, graded again after the round. The scripts of the round aren't here, and neither are 11 of its 91 tasks.

## Three levels of effort

`effort/` has [two steps for three levels of `prompt_effort`](effort/README.md), each with its rule. The first asked Sonnet for the level of 103 prompts whose results are known, for $0.81. Easy ones got `medium` in 112 of 114 answers. The second is the smallest paid round, and it hasn't run.

## The two hardest tasks

`climb/` holds the study of [two tasks on stronger settings](../docs/BENCHMARK_OPUS_5.6_2026-12-26.md#the-two-hardest-tasks-on-stronger-settings): `csv-import-rules` and `sync-loses-edits` of the everyday round, on six settings without the plugin.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. `2026-12-27-everyday` in it is the results folder of the everyday round. |
| `runs.csv` | One line for each run, also for one set aside. `setting` is the model and the effort. `disputed` is 1 where a run missed nothing but the line that can be read in two ways. `rules_hash` is the hash of `RULES.md` that the run was made under. |
| `recount.py` | Prints the page's table and figures from `runs.csv` and the medium runs in `everyday/runs.csv`. No paid call. |

The scripts are those of the everyday round with other settings and limits, and aren't here. The rule names `look.py`, which looked for the disputed line in what the runs wrote. A second script of ours found the same ones among the 96 runs.

## The round on work with agents

`agents/` holds the round of [docs/BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md](../docs/BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md): 21 tasks, each set off by a command that starts agents, with and without the plugin, in a Fable 5.2 session and in an Opus 5.6 session at medium. It has a rule and scripts of its own, so `run.py` and `analyze.py` don't read it.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. |
| `runs.csv` | One line for each run, also for one set aside. `visible_ok` is 1 where a person would see nothing wrong, and `solved` where the check passed too. `sessions` says how each of its sessions ended: `end` is by itself, the others are by force. A run `killed` by a reset has the money that was reserved for it as its price. `left` counts the jobs that each left behind. `usd` is the price by the transcripts, and `usd_gap` the most by which it differs from Claude Code's own total for a session that ended by itself. `load_start` and `load_end` have what a fixed small job took and its CPU time, in seconds. |
| `conversations.csv` | One line for each main conversation and each agent of the runs that count: what it was started for, its model, effort, tokens and cost. |
| `recount.py` | Reads both files by the rule and prints the reading, and then the page's other figures. No paid call. |
| `rule.py`, `read.py`, `sim.py` | The rule as code, the reading, and how often the rule is wrong. |
| `run.sh`, `conf.py`, `step.py`, `loop.py`, `money.py` | The round itself: what runs, in which order, until when, and what it may cost. |
| `commands/` | The four commands that set the tasks off. |
| `prove.py`, `fake.py`, `api.py` | Free proofs of all that, with a stand-in for `claude` and one for the API. |
| `pagewords.py`, `publish.py`, `judged.py` | The page's words for each way that the round could come out, what wrote the page, and what looks at the build that goes out. |
| `FROZEN.json` | The hashes that the scripts, the rule, the plugin and the tasks had as the round began. |

The scripts here differ from those hashes in 3 lines that named folders of one machine. Sixteen of the tasks are in [`tasks/`](tasks). The other five aren't in this repository, so the round can't be run again from here as it was.

## The round in a Fable session

`fable/` holds the round of [docs/BENCHMARK_FABLE_5.2.md](../docs/BENCHMARK_FABLE_5.2.md): 21 tasks, each set off by a command that starts agents, in a Fable 5.2 session at medium and at xhigh. It has a rule and scripts of its own, so `run.py` and `analyze.py` don't read it.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. |
| `AMENDMENT-1.md` | The higher money limit, and notes on what happened during the round. All of it was written before anything was read by side. A clause on how the login was checked is left out. |
| `AMENDMENT-2.md` | The higher money limit of the repeats, written before anybody had read whether one of them solved its task. |
| `runs.csv` | One line for each run, also for one set aside. `step` is `main` for the first run of each task, `again` for the repeats of three tasks, and `gate` for the runs that tried out the setup. `side` is the arm. `visible_ok` is 1 where the last session ended by itself with nothing wrong that a person would see, and `solved` where the check passed too. `sessions` says how each of its sessions ended: `end` is by itself, `time`, `price`, `ceiling` and `stopped` are by force. A run `killed` by a reset has the money that was set aside for it as its price, and nothing else. `usd` is the price by the transcripts, and `usd_told` Claude Code's own total, where the last session ended by itself. `refused` counts the refused tool calls that Claude Code named, and `refused_unseen` those that only the transcripts show. |
| `conversations.csv` | One line for each main conversation and each agent of the runs that count: what it was started for, its model, effort, tokens and cost. In the runs where `usd` is over a cent below `usd_told`, these lines add up to more than `usd`, but for one repeat where they add up to it. |
| `recount.py` | Reads both files by the rule and prints the reading, and then the page's other figures. No paid call. |
| `rule.py`, `read.py`, `sim.py` | The rule as code, the reading, and how often the rule is wrong. |
| `run.sh`, `conf.py`, `step.py`, `loop.py`, `money.py` | The round itself: what runs, in which order, until when, and what it may cost. |
| `amended.py`, `amended2.py`, `continue.sh` | The same steps with the higher money limits, and what started them once the old one was reached. They expect the scripts in a folder `code` beside them, or in the one that `REAL_AMENDS` names. |
| `commands/` | The four commands that set the tasks off. |
| `prove.py`, `fake.py` | Free proofs of all that, with a stand-in for `claude`. |
| `FROZEN.json` | The hashes that the scripts, the rule, the plugin and the tasks had as the round began. |

The scripts here differ from those hashes in 4 lines that named folders of one machine. Sixteen of the tasks are in [`tasks/`](tasks). The other five aren't in this repository, so the round can't be run again from here as it was.

<!--block links-->

[bench]: ../docs/BENCHMARK_OPUS_5.6.md
[every task]: ../docs/BENCHMARK_OPUS_5.6.md#every-task
[doubts]: ../docs/BENCHMARK_OPUS_5.6.md#before-you-quote-this
[rule]: ../bench/always/RULES.md
[round]: ../bench/always

<!--/block-->
