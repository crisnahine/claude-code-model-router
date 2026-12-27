<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="ARCHITECTURE.md">Architecture</a> &nbsp;&middot;&nbsp; Next: <a href="GLOSSARY.md">Glossary</a></p>
<!-- End of page head. -->

# Strategy

**The goal: a session costs less than on Opus alone and solves as much, within a limit that is fixed before the benchmark runs.**

## What won

- **[Session routing](GUIDE.md#session-routing) won [the round of 0.3.2](BENCHMARK_0.3.2.md)** against Opus 5.6 alone, on 40 everyday tasks, 6 runs a side. A task cost 0.78 times as much (95% range 0.71 to 0.86). 233 of 240 runs were solved, against 237.
- **Plain Sonnet 5.6 was cheaper still:** 0.53 times, with 234 solved.
- **The saving comes only from work that moved to Sonnet.** What stayed on Opus [cost about the same](BENCHMARK_0.3.2.md#before-you-quote-this).
- **In a Fable session choosing models for agents cost less** (0.3.1, <!--f fable_tasks-->20<!--/f--> tasks that start agents): <!--f fable_medium_times-->0.56 times<!--/f--> at `medium` and <!--f fable_xhigh_times-->0.30 times<!--/f--> at `xhigh`. With Model Router at `xhigh` the work cost <!--f fable_cross-->1.01 times<!--/f--> as much as without it at `medium` (95% range <!--f fable_cross_range-->0.85 to 1.21<!--/f-->), and plain Opus 5.6 did the tasks [for less](BENCHMARK_0.3.1_FABLE.md#before-you-quote-this).

## Why it wins

1. **Sonnet sorts each prompt, with one word.** Haiku took one prompt in five for easier than it was, and Sonnet none ([120 prompts](GUIDE.md#session-routing)).
2. **Ordinary work goes to Sonnet, and work where a mistake would stay hidden to the session's own model**, or to Opus in a Fable session. A review that only says what is wrong is Sonnet's from 5.6 on. In our trial 44 of 48 went there. Of 286 answers on hard prompts 2 went too low, and none of the 24 on reviews of access or shared state (not published).
3. **A conversation only moves up, and never above the session's own model.** Each move pays for the whole text again, since the prompt cache belongs to one model. Where the sorting fails, the session's own model answers.
4. **The prompt cache is left alone.** The guide for agents stands under the list of agents, so the tools and the system prompt stay as in any session. A cold start on Opus cost $0.1558 before that and $0.0416 after (6 one-line sessions of ours, not published).
5. **Effort stays low.** A moved conversation runs at its new model's effort, and at most at the session's. An agent nobody chose one for gets `high` at most, since more [gains little for its cost](GUIDE.md#effort).

## Still open

- **The round on this build**, which has changed since 0.3.2 was measured. <!-- to fill: the round on the final build: its cost against Opus 5.6 alone with the range, the solved runs, and the link to its page -->
- **A checker after large changes**, which writes and runs cases of its own. It isn't tested yet. <!-- to fill: the trial of the checker that writes and runs its own cases: its rule, its figures, and whether it stays -->

## Tried and dropped

- **Only choosing models for agents in an Opus session** (0.3.1): [no proven saving](BENCHMARK_0.3.1.md), 0.94 times the cost at medium effort (95% range 0.83 to 1.05).
- **Haiku for changes to code:** a blind review [found more serious faults](GUIDE.md#session-routing).
- **High effort everywhere:** a session at `xhigh` with the plugin cost [1.29 times](BENCHMARK_0.3.1.md) one at `medium` without it (95% range 1.02 to 1.63, not proven in dollars).
- **Notes with general advice at a session's start:** they didn't win. No figure is published.
- **The first wording for reviews:** 41 of 48 went to Sonnet, and its rule asked for 90 in 100 (commit `2474bc4d`).
- **A sorting line that sends large builds from a page of rules to Opus:** it sent 48 of 48 there, and 0 of 48 ordinary changes. But Opus's own work went lower 6 of 286 times (2.1 in 100, and its rule allowed 2), among it 2 of 12 answers on reviews of access rights. A later try needs new prompts (our trial, not published).
- **A second look at Sonnet's finished work by one request without tools:** Haiku asked three times, Sonnet and Opus each named 4 of 14 known faults, and its rule asked for 7. So hard work stays on Opus (our trial, not published).

## What may not change without a new won round

Paths start at `plugins/model-router/`.

| Part | File | Why |
| :- | :- | :- |
| **Sorting text** | `hooks/core/conversation.ts` | It says what Sonnet gets, and that is the whole saving |
| **Who sorts** | `hooks/core/conversation.ts`, `hooks/mod/conversation.ts` | Sonnet, low effort, 20 tokens, 4 seconds. A weaker sorter sends hard work too low |
| **Which model answers** | `hooks/mod/conversation.ts`, `hooks/mod/live.ts` | Only up, and `auto` only close to what was tested |
| **Effort after a move** | `hooks/mod/conversation.ts`, `hooks/core/session.ts` | More effort can eat up what the cheaper model saves |
| **Option defaults** | `.claude-plugin/plugin.json` | They are what a new user gets |
| **Guide text** | `hooks/core/guide.ts` | Claude chooses each agent's model by it |
| **Guide place** | `hooks/mod/guide.ts` | Anywhere before the conversation it costs the shared cache |

`bench/won.json` has a fingerprint of what each part does, and the round that won with it or `pending`. `tests/mod/won.test.ts` fails when a part does something else, and tidying the code changes nothing there. `python3 tools/won.py` says how each part stands.

**All else may change freely**, with its tests and pages: the view, what a person reads, the limits, the path without mods, support for a newer Claude Code, and a new option that is off as shipped. Where it adds text to every session, measure with `python3 bench/overhead.py`.

## How to change a protected part

1. **Try it for free**, with no benchmark run. First write down the rule: how many prompts, and what has to come out. Use easy and hard prompts that nobody tuned the text on, and new ones after a failed trial. For the guide, run the [live evals](TESTING.md#live-evals).
2. **Go on with it on a branch:** `python3 tools/won.py --pending "what you are trying"`. The tests then pass, and a release fails.
3. **Run [a round](../bench/README.md#the-everyday-round)** by a rule fixed before the first paid run. In `claude -p` the option `auto` does nothing, so use `always`. Publish the result whichever way it goes.
4. **Won? Renew the record** with the round's page: `python3 tools/won.py --renew docs/BENCHMARK_0.3.2.md`. The page has to name its verdict and the commit that ran, with the same protected parts. **Not won?** Undo the change, and add a line under "Tried and dropped".

## When a new model comes out

Claude Code moves `haiku`, `sonnet` and `opus` to a new version by itself, so the plugin uses it at once. Try this before the sorting relies on it, and change the sorting text by the steps above where a trial fails:

- **A new Sonnet** sorts and does the ordinary work from its first day. Have it sort held-out prompts by the last trial's rule. Then have it do the tasks in `bench/everyday/tasks/` that went to Sonnet, and compare what it solves.
- **A new Opus:** `auto` leaves its sessions alone until a round is won in one. `always` doesn't wait.
- **A new Haiku** keeps to single looks and commands until a trial and a round give it more.
- **A new family** gets no line in the sorting text before that either.
