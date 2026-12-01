## Decision rounds

Four small rounds ran on 2026-12-01. The first three each tested one default, with a rule written before it ran. The rule of the first, `quick-tasks`, pointed to `off`, and the default stays `strict` by the owner's decision. The other two changed a shipped default. They ran at commit `fc7e46e3` on Claude Code 2.1.333: 104 of 104 planned runs, none stopped by a budget or a time limit. The fourth, `default-check`, is no decision round: it measures the plugin with `delegation` off against a stock session, with 20 runs at commit `f21fba74` on the same Claude Code version. It is no check of the default. A login token paid for all four (`auth` is `none`), and cost is Claude Code's list-price estimate.

`bench/round.py` reads each round and compares every arm with one control, with a verdict on pass rate (exact one-sided Fisher test at 5%) and one on cost (cost per solved task, and a one-sided Mann-Whitney test at 5% on per-run cost). The rule of each decision round names its control. Each arm has 6 to 10 runs, so a round shows only a large gap, and none of these lines is a judged verdict. This page claims no saving for the router from them. The raw rows of these rounds are in `bench/results/rounds/` (`r4.jsonl`, `r2.jsonl`, `r3.jsonl` and `v1.jsonl`), with their transcript paths removed, and the tables below are `round.py`'s output as it printed.

The rows name each arm as the commit that ran them did. Where today's name differs, the round says so. Each round ends with the commands to run it again under today's names, and the command that reads its published rows under the names they carry. Those arms load the plugin as it is, with `delegation` at `strict`, the default, as the first three rounds ran it. The one arm that sets `delegation` to `off` is `plugin-off-plain`.

### `quick-tasks`: 50 runs on 2026-12-01, $10.00, session on `claude-opus-5-5`

On quick tasks, the stock arm beat the plugin's strict arm: both solved 10 of 10, and stock cost 34.1% less per solved task. The rule set before the run pointed to `off`: a stock session, the arm with no delegation, cost less per solved task with the same number solved. The round had no arm with the plugin at `off`. The default stays `strict` by the owner's decision. The round measured cost on quick tasks, and it could see neither correctness, since every arm solved 10 of 10, nor a long coordinating session, which is what `strict` is for.

The question: does handing quick work to agents pay, when the session could do it in a few calls? Five tasks (`bugfix-median`, `bugfix-pagination`, `impl-merge-customers`, `research-latency`, `fanout-three-lookups`), 2 runs each, so 10 runs an arm, on an Opus session. Every arm but `defaults` got the brief as it is, with no instruction to delegate.

- `plugin-plain`: the plugin under `delegation: strict`, the default. This is the control.
- `plugin-reworded-plain`: the same, with the spawn advice in the delegation note reworded to hand over reading, long checks and independent parts, and to do a quick change in the session.
- `defaults-plain`: stock Claude Code, told nothing about delegating.
- `defaults-plain-low`: stock at low effort. For information only; no rule reads it.
- `defaults`: stock, told to delegate.

The rule: change to a candidate if its solved count is at least the control's and its cost is shown lower; keep the control if no candidate is shown to cost less.

```
arm                          runs solved stopped      cost per solved median wall
defaults                       10     10       0   $3.1144    $0.3114         31s
defaults-plain                 10     10       0   $1.4687    $0.1469         14s
defaults-plain-low             10     10       0   $1.2787    $0.1279         14s
plugin-plain                   10     10       0   $2.2299    $0.2230         44s
plugin-reworded-plain          10     10       0   $1.9033    $0.1903         20s

defaults against plugin-plain
  pass rate: no difference shown - solved 10 of 10 against 10 of 10, one-sided Fisher p 1.000 for higher, 1.000 for lower; by task, higher 0, lower 0, same 5
  cost: higher shown - per solved task +39.7%, per run +51.6% (median), one-sided Mann-Whitney on per-run cost p 0.993 for lower, 0.009 for higher

defaults-plain against plugin-plain
  pass rate: no difference shown - solved 10 of 10 against 10 of 10, one-sided Fisher p 1.000 for higher, 1.000 for lower; by task, higher 0, lower 0, same 5
  cost: lower shown - per solved task -34.1%, per run -26.5% (median), one-sided Mann-Whitney on per-run cost p 0.000 for lower, 1.000 for higher

defaults-plain-low against plugin-plain
  pass rate: no difference shown - solved 10 of 10 against 10 of 10, one-sided Fisher p 1.000 for higher, 1.000 for lower; by task, higher 0, lower 0, same 5
  cost: lower shown - per solved task -42.7%, per run -29.1% (median), one-sided Mann-Whitney on per-run cost p 0.000 for lower, 1.000 for higher

plugin-reworded-plain against plugin-plain
  pass rate: no difference shown - solved 10 of 10 against 10 of 10, one-sided Fisher p 1.000 for higher, 1.000 for lower; by task, higher 0, lower 0, same 5
  cost: no difference shown - per solved task -14.6%, per run -5.2% (median), one-sided Mann-Whitney on per-run cost p 0.137 for lower, 0.879 for higher
```

The outcome: `defaults-plain` solved 10 of 10 like the control and its cost was shown lower (per solved task -34.1%, per run -26.5% at the median). The reworded note was not shown to cost less (-14.6%, p 0.137). The rule pointed to `off`. The default stays `strict` by the owner's decision, and `off` is a setting for small jobs the session does itself unless it chooses to hand them out or you ask. `defaults`, stock told to delegate, cost more than the control (+39.7% per solved task). That is a line of this round and no judged verdict, and this page makes no saving claim from it.

What it cannot show: quality, since every arm solved every run; a Fable session; a long session whose context fills; or any split by kind of task.

To run it again:

```bash
python3 bench/run.py --extra-configs bench/rounds.json --configs plugin-plain plugin-reworded-plain defaults-plain defaults-plain-low defaults \
    --tasks bugfix-median bugfix-pagination impl-merge-customers research-latency fanout-three-lookups \
    --runs 2 --seed 4 --batch r4 --model claude-opus-5-5 --budget 1.5 --timeout 900 --max-total 30 \
    --out ~/.config/model-router-bench/results/rounds/r4.jsonl
python3 bench/round.py ~/.config/model-router-bench/results/rounds/r4.jsonl --control plugin-plain
python3 bench/round.py bench/results/rounds/r4.jsonl --control plugin-plain
```

Add `plugin-off-plain` to `--configs` to see the plugin with `delegation` off beside the others.

### `review-level`: 24 runs on 2026-12-01, $10.47, session on `claude-opus-5-5`

The question: does the `complex` level need Opus, and does handing a review to an agent help at all? One task, `review-seeded-diff`, a diff with 10 seeded defects. A run passes when it finds all 10 with at most 2 stray findings. 6 runs an arm, on an Opus session.

- `plugin`, the control: the plugin with the `complex` level on Sonnet at `high`, as 0.2.3 shipped it. Today's name for it is `plugin-complex-sonnet-high`.
- `plugin-complex-opus-high`: the plugin with the `complex` level on Opus at `high`, which ships now. Today it is the `plugin` arm.
- `defaults`: stock, told to delegate.
- `defaults-plain`: stock, with the brief as it is, so the session does the review itself.

The rule: change to the Opus level, or to the main session, if that arm's pass rate is shown higher than the control's.

```
arm                          runs solved stopped      cost per solved median wall
defaults                        6      2       0   $2.7147    $1.3574         73s
defaults-plain                  6      4       0   $2.1544    $0.5386         43s
plugin                          6      0       0   $1.6875        n/a         58s
plugin-complex-opus-high        6      4       0   $3.9096    $0.9774        102s

defaults against plugin
  pass rate: no difference shown - solved 2 of 6 against 0 of 6, one-sided Fisher p 0.227 for higher, 1.000 for lower; by task, higher 1, lower 0, same 0
  cost: no difference shown - per solved task is n/a, an arm solved nothing

defaults-plain against plugin
  pass rate: gain shown - solved 4 of 6 against 0 of 6, one-sided Fisher p 0.030 for higher, 1.000 for lower; by task, higher 1, lower 0, same 0
  cost: no difference shown - per solved task is n/a, an arm solved nothing

plugin-complex-opus-high against plugin
  pass rate: gain shown - solved 4 of 6 against 0 of 6, one-sided Fisher p 0.030 for higher, 1.000 for lower; by task, higher 1, lower 0, same 0
  cost: no difference shown - per solved task is n/a, an arm solved nothing
```

The outcome: both candidates were shown higher, 4 of 6 against 0 of 6 (p 0.030 each). `defaults`, told to delegate, solved 2 of 6, which was not shown higher (p 0.227). The control found 9 of the 10 defects in 5 runs and 8 in one, and missed the lock order deadlock in `refunds._cancel` in all 6 runs. The Opus level missed it in 2 of 6 runs, `defaults-plain` in 2 of 6 and `defaults` in 3 of 6. No cost verdict is possible, since the control solved none. The Opus level spent $3.91 over its 6 runs and the control $1.69.

The changes: the `complex` level, `architect` and `reviewer` run on Opus at `high`.

What it cannot show: review quality in general, since this is one task graded on recall with a limit on false alarms; the agent definitions as such, since the round measures the level; or a difference between the Opus level and the session reviewing alone, which both solved 4 of 6.

To run it again:

```bash
python3 bench/run.py --extra-configs bench/rounds.json --configs plugin-complex-sonnet-high plugin defaults defaults-plain \
    --tasks review-seeded-diff --runs 6 --seed 2 --batch r2 --model claude-opus-5-5 --budget 4 --timeout 1800 --max-total 80 \
    --out ~/.config/model-router-bench/results/rounds/r2.jsonl
python3 bench/round.py ~/.config/model-router-bench/results/rounds/r2.jsonl --control plugin-complex-sonnet-high
python3 bench/round.py bench/results/rounds/r2.jsonl --control plugin
```

### `review-session-effort`: 30 runs on 2026-12-01, $12.36, sessions on `claude-opus-5-5` and `claude-sonnet-5-5`

The question: at what effort should a Sonnet session be recommended, and does an Opus session at `medium` do better? The same task, 6 runs an arm, five session settings, each the plugin as it was at that commit:

- `s-opus-medium`: Opus at `medium`.
- `s-sonnet-medium`, `s-sonnet-high`, `s-sonnet-xhigh`, `s-sonnet-max`: Sonnet at that effort.

In every arm the session handed the review to Sonnet agents, so the round measures the coordinating session's effort with the reviewing agent the same.

The rules: change the Sonnet recommendation to `high` if `s-sonnet-xhigh`'s pass rate is not shown higher than `s-sonnet-high`'s and its cost is shown at least 15% higher. Drop Sonnet from the recommended setups if `s-opus-medium` is shown higher, or equal at a shown lower cost.

`round.py` printed the comparisons once with `s-sonnet-high` as the control and once with `s-sonnet-xhigh`. Both prints have the same table:

```
arm                          runs solved stopped      cost per solved median wall
s-opus-medium                   6      1       0   $1.7589    $1.7589         65s
s-sonnet-high                   6      2       0   $1.3206    $0.6603         65s
s-sonnet-max                    6      1       0   $5.9653    $5.9653        425s
s-sonnet-medium                 6      2       0   $1.4407    $0.7203         57s
s-sonnet-xhigh                  6      1       0   $1.8729    $1.8729         85s

s-opus-medium against s-sonnet-high
  pass rate: no difference shown - solved 1 of 6 against 2 of 6, one-sided Fisher p 0.909 for higher, 0.500 for lower; by task, higher 0, lower 1, same 0
  cost: higher shown - per solved task +166.4%, per run +31.3% (median), one-sided Mann-Whitney on per-run cost p 0.998 for lower, 0.003 for higher

s-sonnet-max against s-sonnet-high
  pass rate: no difference shown - solved 1 of 6 against 2 of 6, one-sided Fisher p 0.909 for higher, 0.500 for lower; by task, higher 0, lower 1, same 0
  cost: higher shown - per solved task +803.4%, per run +372.1% (median), one-sided Mann-Whitney on per-run cost p 0.998 for lower, 0.003 for higher

s-sonnet-medium against s-sonnet-high
  pass rate: no difference shown - solved 2 of 6 against 2 of 6, one-sided Fisher p 0.727 for higher, 0.727 for lower; by task, higher 0, lower 0, same 1
  cost: no difference shown - per solved task +9.1%, per run +1.1% (median), one-sided Mann-Whitney on per-run cost p 0.595 for lower, 0.468 for higher

s-sonnet-xhigh against s-sonnet-high
  pass rate: no difference shown - solved 1 of 6 against 2 of 6, one-sided Fisher p 0.909 for higher, 0.500 for lower; by task, higher 0, lower 1, same 0
  cost: higher shown - per solved task +183.7%, per run +42.7% (median), one-sided Mann-Whitney on per-run cost p 0.998 for lower, 0.003 for higher
```

With `s-sonnet-xhigh` as the control:

```
s-opus-medium against s-sonnet-xhigh
  pass rate: no difference shown - solved 1 of 6 against 1 of 6, one-sided Fisher p 0.773 for higher, 0.773 for lower; by task, higher 0, lower 0, same 1
  cost: no difference shown - per solved task -6.1%, per run -8.0% (median), one-sided Mann-Whitney on per-run cost p 0.532 for lower, 0.532 for higher

s-sonnet-high against s-sonnet-xhigh
  pass rate: no difference shown - solved 2 of 6 against 1 of 6, one-sided Fisher p 0.500 for higher, 0.909 for lower; by task, higher 1, lower 0, same 0
  cost: lower shown - per solved task -64.7%, per run -29.9% (median), one-sided Mann-Whitney on per-run cost p 0.003 for lower, 0.998 for higher

s-sonnet-max against s-sonnet-xhigh
  pass rate: no difference shown - solved 1 of 6 against 1 of 6, one-sided Fisher p 0.773 for higher, 0.773 for lower; by task, higher 0, lower 0, same 1
  cost: higher shown - per solved task +218.5%, per run +230.9% (median), one-sided Mann-Whitney on per-run cost p 0.998 for lower, 0.003 for higher

s-sonnet-medium against s-sonnet-xhigh
  pass rate: no difference shown - solved 2 of 6 against 1 of 6, one-sided Fisher p 0.500 for higher, 0.909 for lower; by task, higher 1, lower 0, same 0
  cost: lower shown - per solved task -61.5%, per run -29.1% (median), one-sided Mann-Whitney on per-run cost p 0.015 for lower, 0.990 for higher
```

The outcome: `s-sonnet-xhigh` solved 1 of 6 against `s-sonnet-high`'s 2 of 6, which is not shown higher (p 0.909), and its cost per solved task was shown 183.7% higher (42.7% per run at the median). The first rule is met. `s-opus-medium` solved 1 of 6, no more than any Sonnet arm, and its cost was shown higher than `s-sonnet-high`'s (+166.4%) and not shown lower than `s-sonnet-xhigh`'s (-6.1%). The second rule is not met. No arm's pass rate was shown different from another's: every arm solved 1 or 2 of 6. The round does not tell `s-sonnet-medium` from `s-sonnet-high` (2 of 6 each, cost per solved task +9.1%, no difference shown). `s-sonnet-max` cost most, with a median wall time of 425 seconds.

The change: the recommended effort for a Sonnet session is `high`, where it was `xhigh`.

What it cannot show: a gap smaller than about 4 runs of 6, or anything about a session that does the review itself, since here every session handed it to Sonnet agents.

To run it again:

```bash
python3 bench/run.py --extra-configs bench/rounds.json --configs s-opus-medium s-sonnet-medium s-sonnet-high s-sonnet-xhigh s-sonnet-max \
    --tasks review-seeded-diff --runs 6 --seed 3 --batch r3 --budget 4 --timeout 1800 --max-total 80 \
    --out ~/.config/model-router-bench/results/rounds/r3.jsonl
python3 bench/round.py ~/.config/model-router-bench/results/rounds/r3.jsonl --control s-sonnet-high
python3 bench/round.py ~/.config/model-router-bench/results/rounds/r3.jsonl --control s-sonnet-xhigh
python3 bench/round.py bench/results/rounds/r3.jsonl --control s-sonnet-high
python3 bench/round.py bench/results/rounds/r3.jsonl --control s-sonnet-xhigh
```

The `s-*` arms load the plugin as it ships. The round ran a plugin with the `complex` level and the reviewer on Sonnet and `delegation` at `strict`. Today those arms put the review on Opus, so they no longer measure the session's effort over a Sonnet reviewer. To repeat the round as it ran, check out `fc7e46e3` and run the same commands there.

### `default-check`: 20 runs on 2026-12-01, $3.44, session on `claude-opus-5-5`

With `delegation` off, the plugin started no agent and cost 13.0% more per run at the median than a stock session on the same quick tasks. Both arms solved 10 of 10.

The question: what does the plugin with `delegation` off cost on small jobs, against a stock session? This is no decision round and has no rule. It measures that setting, not the default, at commit `f21fba74`, the commit that ran the round. The same five quick tasks (`bugfix-median`, `bugfix-pagination`, `impl-merge-customers`, `research-latency`, `fanout-three-lookups`), 2 runs each, so 10 runs an arm, on an Opus session. Both arms got the brief as it is.

- `plugin-plain`: the plugin with `delegation` off, as the commit ran it. Today's name for it is `plugin-off-plain`; the published rows keep `plugin-plain`.
- `defaults-plain`: stock Claude Code, told nothing about delegating. This is the control.

```
arm                          runs solved stopped      cost per solved median wall
defaults-plain                 10     10       0   $1.5713    $0.1571         16s
plugin-plain                   10     10       0   $1.8726    $0.1873         19s

plugin-plain against defaults-plain
  pass rate: no difference shown - solved 10 of 10 against 10 of 10, one-sided Fisher p 1.000 for higher, 1.000 for lower; by task, higher 0, lower 0, same 5
  cost: higher shown - per solved task +19.2%, per run +13.0% (median), one-sided Mann-Whitney on per-run cost p 1.000 for lower, 0.000 for higher

per task, solved of runs and cost per solved task
  bugfix-median: defaults-plain 2/2 $0.0967, plugin-plain 2/2 $0.1141
  bugfix-pagination: defaults-plain 2/2 $0.0981, plugin-plain 2/2 $0.1043
  fanout-three-lookups: defaults-plain 2/2 $0.1696, plugin-plain 2/2 $0.2625
  impl-merge-customers: defaults-plain 2/2 $0.2843, plugin-plain 2/2 $0.2944
  research-latency: defaults-plain 2/2 $0.1370, plugin-plain 2/2 $0.1611
```

The outcome: both arms solved 10 of 10, and no run in either arm started an agent. The plugin arm cost 13.0% more per run at the median and 19.2% more per solved task, shown higher (p 0.000). The rows point to two sources of the extra cost. On the two bug fixes both arms took the same number of turns, and the plugin still cost 6% to 18% more per solved task, which fits the session note and the plugin's hooks. Three plugin runs, both `fanout-three-lookups` runs and one `research-latency` run, took 2 more turns than stock. 8 of the 10 plugin runs logged one gate event; the rows keep the count, not the kind.

What it cannot show: more than a large gap, with 10 runs an arm; a harder or longer task; or a Sonnet or Fable session.

To run it again:

```bash
python3 bench/run.py --extra-configs bench/rounds.json --configs plugin-off-plain defaults-plain \
    --tasks bugfix-median bugfix-pagination impl-merge-customers research-latency fanout-three-lookups \
    --runs 2 --seed 5 --batch v1 --model claude-opus-5-5 --budget 1.5 --timeout 900 --max-total 12 \
    --out ~/.config/model-router-bench/results/rounds/v1.jsonl
python3 bench/round.py ~/.config/model-router-bench/results/rounds/v1.jsonl --control defaults-plain
python3 bench/round.py bench/results/rounds/v1.jsonl --control defaults-plain
```
