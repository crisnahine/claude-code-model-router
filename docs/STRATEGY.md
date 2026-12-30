<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="ARCHITECTURE.md">Architecture</a> &nbsp;&middot;&nbsp; Next: <a href="GLOSSARY.md">Glossary</a></p>
<!-- End of page head. -->

# Strategy

**The goal: a session costs less than on Opus alone and solves as much, within a limit that is fixed before the benchmark runs.**

## What won

- **[Session routing](GUIDE.md#session-routing) won [its newest round, of <!--f month-->December 2026<!--/f-->](BENCHMARK_OPUS_5.6.md)** against <!--f opus-->Opus 5.6<!--/f--> alone, on <!--f tasks-->48<!--/f--> tasks, <!--f each-->4<!--/f--> runs a side. With the option at <!--f setting-->`always`<!--/f--> a task cost <!--f saved-->25% less<!--/f--> on average (95% range <!--f saved_range-->18% to 31%<!--/f-->). It solved <!--f solved-->184 of 192<!--/f--> runs, and Opus alone <!--f solved_opus-->184<!--/f-->.
- **It had won [the round before](BENCHMARK_OPUS_5.6_2026-12-26.md) too,** with an earlier build at `auto`, on other tasks.
- **So it is on by default, at `auto`.** The maintainer decided that on 28 December 2026. `auto` sorts as `always` does, but acts only in [the sessions it is for](GUIDE.md#session-routing). Those run on the model that was measured, at its effort or below, nothing names a model for them, and `claude -p` isn't one. No round has compared the two defaults. Both rounds ran in `claude -p`, so sessions at a terminal or in an app, where `auto` acts, weren't measured, and neither were conversations of many prompts ([still open](#still-open)).
- **The other defaults stood their own round.** In [the benchmark of the settings](BENCHMARK_SETTINGS_2026-12.md), of December 2026 at `xhigh`, no other value of `agent_effort` or `verify_gate` was better. `agent_effort` at `high` and `session_family` stand in [your own override file](GUIDE.md#override-files), and not in `/config`. No round stands behind the look, `cast`.
- **[`prompt_effort`](GUIDE.md#effort-for-each-prompt) was better at `on` there, and is off by default all the same.** Conversations cost <!--f settings_talk-->25% less<!--/f-->, and by the rule the work didn't suffer. The build that ran put hard prompts at `xhigh` and ordinary ones at `medium`. On 30 December 2026 the maintainer decided that Sonnet names the level of each prompt in an Opus session: `medium`, `high` or `xhigh`, whatever the session's level. Three levels weren't measured. Claude Code's own default is `medium`, and against that a task cost <!--f settings_over_medium-->29% more<!--/f--> with two. So on by default it could raise most people's bill. In `claude -p` it never gives a prompt more than the session has. With a HIPAA configuration, where it would cost the prompt cache, it does nothing.
- **Plain <!--f sonnet-->Sonnet 5.6<!--/f--> was the cheapest:** <!--f sonnet_saved-->44% less<!--/f-->, with <!--f solved_sonnet-->181<!--/f--> solved. Against plain Sonnet the work cost <!--f over_sonnet-->34% more<!--/f--> per task with Model Router, and <!--f over_sonnet_all-->43% more<!--/f--> in dollars. It solved <!--f router_to_sonnet_apart-->1.6 runs in 100 more<!--/f--> (95% range <!--f router_to_sonnet_apart_range-->1.9 in 100 fewer to 5.1 in 100 more<!--/f-->).
- **Only work that leaves Opus can save.** What always stayed there cost <!--f never_more-->1% more<!--/f--> on average ([read this before you quote it](BENCHMARK_OPUS_5.6.md#before-you-quote-this)).
- **In a Fable session choosing models for agents cost less** (December 2026, an earlier version, <!--f fable_tasks-->20<!--/f--> tasks that start agents): <!--f fable_medium_times-->0.56 times<!--/f--> at `medium` and <!--f fable_xhigh_times-->0.30 times<!--/f--> at `xhigh`. With Model Router at `xhigh` the work cost <!--f fable_cross-->1.01 times<!--/f--> as much as without it at `medium` (95% range <!--f fable_cross_range-->0.85 to 1.21<!--/f-->), and plain Opus 5.6 did the tasks [for less](BENCHMARK_FABLE_5.2.md#before-you-quote-this).
- **The guide for agents won [its round, of <!--f agents_month-->December 2026<!--/f-->](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md)** against Claude Code without the plugin, on <!--f agents_of-->20<!--/f--> tasks that start agents, at `medium`. In the Fable 5.2 session a task cost <!--f agents_fable-->50% less<!--/f--> on average with Model Router (95% range <!--f agents_fable_range-->43% to 56%<!--/f-->). In the Opus 5.6 session it cost <!--f agents_opus-->13% less<!--/f--> (<!--f agents_opus_range-->2% to 23%<!--/f-->), but in dollars that isn't proven (<!--f agents_opus_usd_range-->$0.47 less to $0.13 more<!--/f--> a task), so we claim no saving there. Each side solved <!--f agents_fable_solved-->21<!--/f--> of <!--f agents_every-->21<!--/f--> tasks, one run each, so these tasks can't show a loss of quality. One of them, a hard one, isn't in the cost. The tasks don't show that you need Fable, since plain Opus 5.6 solved them too, for <!--f agents_plain_opus_bill-->$45.89<!--/f-->, against <!--f agents_fable_bill-->$49.21<!--/f--> on Fable with Model Router. Before the round we had read sessions on these tasks, and then changed the plugin's guide for Claude in one line. So the round doesn't tell what it saves on other work.

## How it works, and why

1. **Sonnet sorts each prompt, with one word.** With an earlier sorting text Haiku took one prompt in five for easier than it was, and Sonnet none ([120 prompts](GUIDE.md#session-routing)).
2. **Ordinary work goes to Sonnet. Work where a mistake would stay hidden goes to the session's own model**, or to Opus in a Fable session. A single look or command goes to Haiku. From Sonnet 5.6 on, a review that only says what is wrong is ordinary work, unless it is about security, access, shared state or crash recovery. In our trial 44 of 48 such reviews went to Sonnet. Of 286 answers on hard prompts 2 went too low, and none of the 24 on reviews of access or shared state (not published).
3. **A conversation only moves up, until `/clear` or a compaction, and never above the session's own model.** Each move pays for the whole text again, since the prompt cache belongs to one model. A model that the person picks stands for that session. Where the sorting fails, the session's own model answers.
4. **The prompt cache is left alone.** The guide for agents stands under the list of agents, so the tools and the system prompt stay as in any session. A cold start on Opus cost $0.1558 before that and $0.0416 after (6 one-line sessions of ours, not published). Where an organization [manages Claude Code](SECURITY.md#which-part-runs), that list doesn't reach the mod. There the guide stands on purpose in the descriptions of two tools.
5. **Effort stays low.** A moved conversation runs at its new model's effort, and at most at the session's. An agent nobody chose one for gets `high` at most, since on Opus 5.6 more [gains little for its cost](GUIDE.md#effort).

## Still open

- **Session routing in conversations of many prompts, at `medium`.** Both rounds had one request in each session. At `xhigh`, eight conversations of six prompts cost <!--f settings_talk_always_times-->0.87 times<!--/f--> as much with `always`, [which isn't proven](BENCHMARK_SETTINGS_2026-12.md#conversations). In [a simulation](GUIDE.md#what-to-know-before-you-rely-on-it), which isn't published, it saved over a third where no prompt was hard, and cost about 2% more where one in four was. A round with longer ones is planned.
- **`prompt_effort` with three levels.** The build that ran had two, in `claude -p` on Opus 5.6 at `xhigh`. Three weren't measured, nor was a terminal, a session at another level or another model. [Two steps](../bench/effort/README.md) are ready to start.
- **Whether work suffers with `session_routing` at `always` in a session at `xhigh`.** On 14 tasks that look ordinary and need care it solved [104 of 112 runs, against 112](BENCHMARK_SETTINGS_2026-12.md#quality). By the rule that is undecided.
- **The guide for agents on this build.** Its line for Sonnet and its place changed after the two earlier rounds with work that starts agents. The six live evals on that choice passed all of 36 runs. [The round of <!--f agents_month-->December 2026<!--/f-->](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md) on it [was won](#what-won). It can't tell whether anything is saved in an Opus session, what each of the changes does, or what the choosing adds over every agent on Opus.

## Tried and dropped

- **Only choosing models for agents in an Opus session** (December 2026, an earlier version): [no proven saving](BENCHMARK_0.3.1.md), 0.94 times the cost at medium effort (95% range 0.83 to 1.05).
- **Haiku for changes to code:** a blind review [found more serious faults](GUIDE.md#session-routing) (not published).
- **A sentence against the last mistake of `prompt_effort`:** not even tried. One mistake in 142 prompts is too few to test a sentence against: to show that it halves them takes thousands of runs.
- **A check before the turn ends for code that Claude itself changed at `medium`:** not built (December 2026). We played the 142 lowered prompts again, command by command. It would have asked once, for nothing. At the one mistake it would have kept silent, since the tests ran again after the last change and passed. What `xhigh` did there, and `medium` didn't, was to write the rules in code a second time and compare both on random data. Where 100 or more lines of code were new, `xhigh` tried random data or a second version in 46 of 48 runs, and `medium` in 17 of 43. In all 59 runs at `xhigh` that did so, it found one mistake, for some $0.60 a run (not published). So asking for it at `medium` would cost much for what it finds.
- **High effort everywhere:** a session at `xhigh` with the plugin cost [1.29 times](BENCHMARK_0.3.1.md) one at `medium` without it (95% range 1.02 to 1.63, not proven in dollars).
- **The sentence on clear instructions in the first message of the main conversation:** 9 of 24 runs solved with it and 12 of 24 without, at about the same cost, in a Sonnet session on six hard tasks. That can be chance, but nothing spoke for it (our trial of December 2026, not published). Agents read the sentence, by the maintainer's decision.
- **Notes with general advice at a session's start:** they didn't win. No figure is published.
- **The first wording for reviews:** 41 of 48 went to Sonnet, and its rule asked for 90 in 100 (commit `2474bc4d`). Today's wording names three cases that it had missed: a second pass, a pasted change and a settings file.
- **A sorting line that sends large builds from a page of rules to Opus:** it sent 48 of 48 there, and 0 of 48 ordinary changes. But 6 of 286 answers sent Opus's work to a weaker model. That is 2.1 in 100, and the rule of that trial allowed 2. Two of the 6 were among the 12 answers on reviews of access rights. A later try needs new prompts (our trial, not published).
- **A second look at Sonnet's finished work by one request without tools:** Haiku asked three times, Sonnet and Opus each named 4 of 14 known faults, and its rule asked for 7. So hard work stays on Opus (our trial, not published).
- **A checker after large changes,** which writes and runs 12 cases of its own: Sonnet named the known fault in 6 of 16 tries and on 3 of 6 tasks, and its rule asked for 8 and 4. Opus named none in 13 tries and passed its price limit. Neither raised a false alarm on 8 clean answers (our trial, not published).
- **A stronger model or more effort for the two hardest tasks,** without the plugin: [no setting solved both every time](BENCHMARK_OPUS_5.6_2026-12-26.md#the-two-hardest-tasks-on-stronger-settings). They were chosen after their failures, so it is a hint and no more.

## What may not change without a new won round

Paths start at `plugins/model-router/`.

| Part | File | Why |
| :- | :- | :- |
| **Sorting text** | `hooks/core/conversation.ts` | It says what Sonnet gets, and that is the whole saving |
| **Who sorts** | `hooks/core/conversation.ts`, `hooks/mod/conversation.ts` | Sonnet, low effort, 20 tokens, 4 seconds. A weaker sorter sends hard work too low |
| **Which model answers** | `hooks/core/conversation.ts`, `hooks/mod/conversation.ts`, `hooks/mod/live.ts` | Only up, and `auto` only on the model that was tested, at its effort or below |
| **Effort after a move** | `hooks/mod/conversation.ts`, `hooks/core/session.ts` | More effort can eat up what the cheaper model saves |
| **Option defaults** | `.claude-plugin/plugin.json`, and `hooks/core/config.ts` for `agent_effort` | They are what a new user gets. Only here the maintainer may decide without a round (`--decided`), and the record, the release and this page then say so |
| **Guide text** | `hooks/core/guide.ts` | Claude chooses each agent's model by it |
| **Guide place** | `hooks/mod/guide.ts` | In the tools or the system prompt it would cost each session the prompt cache that all sessions share |

`bench/won.json` has a fingerprint of what each part does, and the round that won with it, `pending`, or for the option defaults `decided`. `python3 tools/won.py` prints how each part stands. `tests/mod/won.test.ts` fails when a part does something else in the sessions that it plays, and tidying the code changes nothing there. It doesn't play every case: a change that makes you edit `tests/mod/conversation.test.ts` touches a protected part too. A new session in `tests/mod/won.ts` changes fingerprints as well. After one, run `--renew` with the page of the last won round of each kind: it puts back each part that the measured build did the same way, and leaves the others.

**All else may change freely**, with its tests and pages: the drawings, what a person reads, the limits, the path without mods, support for a newer Claude Code, and a new option that is off as shipped. Where it adds text to every session, measure with `python3 bench/overhead.py`.

## When a new round is due

In two cases, and not for each release:

- **Claude has a new model, or a new version of one.** The figures are about the models that ran, so the pages name those.
- **A protected part changes.** The claim would else be about another design.

**A release that leaves the protected parts alone needs no new round and no new page.** One command proves that a release leaves them alone. `python3 tools/won.py --release origin/main` plays this build, and stops the release where a part differs from what is on record as won. A new model makes a round due, but holds up no release: the pages name the models that ran.

So the pages for readers name Claude's models, the month and the page of the round beside a figure, and no version of the plugin. Where the build that ran was an earlier one, they say so. The page of the round names that build.

## How to change a protected part

1. **Try it small first**, with no benchmark run. It calls a model on the owner's account, about <!--f sort_usd-->a quarter of a cent<!--/f--> for each prompt sorted, so ask first.
   - Write down the rule before you start: how many prompts, and what has to come out. Our trials asked that at least 90 in 100 plain reviews go to Sonnet, and that at most 2 in 100 answers on hard prompts go too low.
   - Use easy and hard prompts that nobody tuned the text on, and new ones after a failed trial. There is no script for this: `sort` in `hooks/mod/conversation.ts` shows the request.
   - For the guide, the [live evals](TESTING.md#live-evals) are the small trial. They are paid too.
2. **Go on with it on a branch**, with a line under `## Unreleased` in the changelog: `python3 tools/won.py --pending "what you are trying"`. The tests then pass, and a release fails.
3. **Run [a round](../bench/README.md#the-round-at-always)** by a rule fixed before the first paid run, and publish the result whichever way it goes. Write two sentences into that rule for step 4, which looks for them: `Model Router won this benchmark` for a win, and `Model Router didn't win this benchmark` for all else. The scripts of the newest one are in `bench/always/`: copy them to a folder of their own, and name the build and new tasks in `conf.py`. Its option stands at `always`, since `auto` does nothing in `claude -p`. That round starts no agent, so it can't judge the guide. For the guide, run the live evals and a round with work that starts agents, as [this one](BENCHMARK_0.3.1.md) was in an Opus session. The folder `bench/fable/` has the rule and the scripts of one in a Fable session, and `bench/agents/` those of the newest, in both kinds of session. [`bench/run.py`](../bench/README.md#running-a-round) runs such tasks too, but it freezes nothing. With it, put a `FROZEN.json` with the `commit` beside the rule before the first paid run. A changed default for agents, such as `agent_effort`, needs a round with agents too, though `won.py` renews `option defaults` by the everyday round.
4. **Won? Renew the record** with the round's page: `python3 tools/won.py --renew <its page>`. Each round has a page of its own. For session routing, follow [these steps](../bench/README.md#renewing-the-figures). For the guide, add the page to `PAGES` in `tools/docs_pages.py` and as a row to the table in `bench/all_rounds.py`, then run `python3 tools/headline.py` and `python3 tools/docs_assets.py`. The page names the verdict and links the round's folder in `bench/`. Its line `**What was measured:**` has the commit that ran, as `FROZEN.json` in that folder has it. One line says what it judged: `**What this round judged:** session routing.`, or `the guide for agents.` in its place. Only those parts are renewed, and only where this build does the same. For the guide, wait until the live evals pass too. Never edit `bench/won.json` by hand: CI plays the measured build again and compares. **Not won?** Undo the change in Git, together with its entry in `bench/won.json`, and add a line under "Tried and dropped".

## When a new model comes out

Claude Code moves `haiku`, `sonnet` and `opus` to a new version by itself, so the plugin uses it at once. Do this as soon as one is out, before the [new round](#when-a-new-round-is-due), and where a trial fails, change the sorting text by the steps above:

- **A new Sonnet** sorts and does the ordinary work from its first day. Have it sort new prompts, by the rule in step 1 above. Then have it do the everyday tasks that went to Sonnet, and compare what it solves. In `bench/everyday/runs.csv` they are the rows of `plugin` whose `ran_on` names Sonnet. `bench/run.py` reads `bench/tasks/` alone, so copy them there on a branch that isn't merged, and run them with `--configs defaults-plain --budget 6 --model <the new Sonnet>`. Without `--budget` a run ends at $0.50 and counts as failed.
- **A new Opus:** `auto` leaves its sessions alone until a round is won in one. `isTested` in `hooks/core/ids.ts` names the version, so change it in the build that the round runs. `tests/test_docs_sentences.py` then names the pages to change. `always` doesn't wait.
- **A new Haiku** keeps to single looks and commands until a trial and a round give it more.
- **A new family** gets no line in the sorting text until a trial and a round give it one.
