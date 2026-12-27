<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="BENCHMARK_0.3.1.md">Benchmark of 0.3.1</a> &nbsp;&middot;&nbsp; Next: <a href="TESTING.md">Testing</a></p>
<!-- End of page head. -->

# Late answers

**Late in a long conversation, Sonnet 5.6 solved 20 of 20 ordinary prompts at the first answer. So did Opus 5.6.** That rules out a failure rate above 13.9% (95%, one-sided), and no lower one.

The option [`session_routing`](GUIDE.md#session-routing), off by default, can keep a conversation on Sonnet while it grows. Our earlier runs had one prompt each, in a fresh session. So we asked: is Sonnet still right when the conversation is long?

## How it was done

- **Two conversations**, each made once, on Sonnet, by two prompts. They held 90,977 and 124,437 tokens.
- **Ten late prompts.** Each went to a copy of both conversations, once on Sonnet and once on Opus. That makes 40 runs in 20 pairs, in an order drawn by lot.
- **The same start.** Both models got the same files, the same conversation and the same prompt. There was no follow-up.
- **The set-up:** Claude Code 2.1.358 at medium effort, in the night to 27 December 2026. Model Router didn't run.
- **Solved** means that the task's check passes, and that the session came to its end. Some checks allow a slip or two. No run here had one. A session that ended without an answer would be a miss.

## The rule

It was fixed before the first paid run, and [here it is word for word](../bench/late/RULES.md):

- **Pass:** Sonnet solves every pair.
- **One miss:** Sonnet runs once more on every pair, and none may fail.
- **Fail:** Sonnet misses two or more. Then a conversation above some size has to go to Opus.
- A pair that Opus misses leaves both sides.
- Only a technical failure is repeated, and nothing by model is read before all 40 runs are in.

## Result

**Pass.** Opus missed no pair, and no run was set aside or repeated. Each run was answered by the model it was meant for, and by no other.

| Task | The work | Sonnet | Opus | Cost on Sonnet | Cost on Opus |
| :- | :- | -: | -: | -: | -: |
| `cachefix-stale-across-services` | Find a cause and fix it | 2 of 2 | 2 of 2 | $0.57 | $0.74 |
| `config-service-timeouts` | Work out settings | 2 of 2 | 2 of 2 | $0.39 | $0.64 |
| `finance-ledger-reconcile` | Compare two lists by rules | 2 of 2 | 2 of 2 | $0.21 | $0.41 |
| `httpkit-v2-six-services` | Move code to a new version | 2 of 2 | 2 of 2 | $0.53 | $0.95 |
| `licence-inventory` | List every licence | 2 of 2 | 2 of 2 | $0.23 | $1.44 |
| `migrate-ledger-v3` | Write a migration | 2 of 2 | 2 of 2 | $0.64 | $1.23 |
| `migrate-logging-six-packages` | Change code in many files | 2 of 2 | 2 of 2 | $1.04 | $1.82 |
| `research-rolled-back-limits` | Answer from documents | 2 of 2 | 2 of 2 | $0.34 | $0.52 |
| `times-in-milliseconds` | Carry out a written plan | 2 of 2 | 2 of 2 | $0.61 | $1.27 |
| `vendor-fields-extract` | Read facts out of contracts | 2 of 2 | 2 of 2 | $0.42 | $1.36 |
| All | | 20 of 20 | 20 of 20 | $4.98 | $10.39 |

## Cost

At list price the test cost $16.56, $1.20 of it for making the conversations. Opus's price per token is twice Sonnet's, and nearly every run read its conversation from the cache.

Sonnet had filled its cache while the conversations were made. Opus had to write each one once, in `vendor-fields-extract` and `licence-inventory`, for about $1.52 together. A real conversation pays that each time it moves to Opus. So these sums don't say what the plugin saves. [The benchmark on Opus 5.6](BENCHMARK_OPUS_5.6_2026-12-26.md) measured that, for single requests alone.

## What it doesn't show

- **20 pairs are few.** The 13.9% counts them as 20 independent draws, but they are ten tasks, twice each, in two conversations. Counted by task, ten of ten rules out only a rate above 25.9%. And they say little about other work.
- **The tasks weren't hard for Sonnet.** In an earlier round of ours it had solved all ten in fresh sessions, twice each, and we knew that when we chose them. Haiku 5.5 solved 19 of those 20. So this shows whether length harms Sonnet, not how far it can go.
- **The router didn't choose them.** In our trials of its sorting, two for each task as a first prompt, nine of the ten went to Sonnet. `cachefix-stale-across-services` went to Opus. So did one of the prompts that made the longer conversation. Without that task Sonnet has 18 of 18, which leaves up to 15.3%. The records of that round and of these trials aren't published.
- **Long in tokens, not in turns.** The late prompt was the third, and about other files than the first two. Whether Sonnet remembers what was said early wasn't tested.
- **Two sizes.** The late prompts started at 91,000 to 96,000 or 125,000 to 129,000 tokens, 109,000 on average. A longer start wasn't tested.
- **Solved isn't well written.** A check doesn't judge how good the code reads.
- **Sonnet made both conversations.** One that Opus had led may go another way.

## Check it yourself

`python3 bench/late/recount.py` counts the published rows again by the rule. With `--grade` it also rebuilds what each run left and runs the task's check on it. Both are free. [The bench's page](../bench/README.md#the-test-of-late-answers) says what is published, and how to run the test again.
