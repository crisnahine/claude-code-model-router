# The rules, fixed before the first paid run

`run.sh free` puts the numbers, the sides, the tasks and the claims of conf.py into this page, freezes the page with the code, the builds and the tasks, and keeps the filled page beside the runs. It refuses while a number is a blank. Each row carries the hash of the filled page. A change after `main` has begun is a new study in a folder of its own.

This study is a proof.

## What runs

- **opus-medium**: claude-opus-5-6 at medium, no plugin
- **sonnet-medium**: claude-sonnet-5-6 at medium, no plugin
- **router**: claude-opus-5-6 at medium, with the plugin and {"session_routing": "always"}

- **How a side starts:** every side alike. The model and the effort stand in the run's own settings.json (`model`, and `effortLevel` under the model in `modelSettings`), as somebody has them who saved a default. No model and no effort is on the command line, since a plugin may take that for the person's pick and leave it alone. A build that does nothing where a settings file names a model needs the option that makes it act; the free proofs stop a side in which nothing is sorted.
- **Rounds:** 4. A round is every task once on every side, in an order drawn by a seed. Every run of a round has started before one of the next does.
- **A single request** gets the request alone. A failure that a person sees goes back to the same session with "This isn't done yet:" and what they saw, at most twice, then to one new session in the same folder. They see: a file that isn't there or can't be read, a shipped test that fails, no file changed, a session past its time, a session that ended without an answer, or a last line NOT DONE. What only the task's own check knows gets no follow-up.
- **A conversation** is an ordered list of prompts for one repository, played into one session. After each prompt, and at most two follow-ups to it, that prompt's own check runs, and then comes the next, solved or not. There is no new session. What the person sees is held against the folder as it was before the prompt: a shipped test counts as it stands then. A prompt can have a pause before it in which nobody types, long enough that the prompt cache is gone. A single request is a conversation of one prompt.
- **Tasks:**

- a-lane-for-each-buoy
- a-turn-at-the-hoists
- attendance-certificates-too-low
- commands-to-the-dock-stations
- creatinine-reagent-recall
- encoder-pool-under-licence
- files-that-open-in-january
- grips-overdue-unlisted
- hanging-plan-for-the-season
- hours-short-in-the-bulletin
- labels-from-recipes
- last-answers-not-saved
- last-ski-bus-marked
- lift-opening-board
- meter-numbers-run-together
- missed-connections
- organic-cover-before-the-audit
- pack-scan-wrong-lot
- park-deliveries-october
- rack-book-double-arm
- recorder-plans-for-winter
- returned-bikes-still-out
- review-auto-release
- review-lots-by-expiry
- review-night-checks-of-scans
- review-nightly-reorder
- review-returns-queue
- review-shared-grid-limits
- scripts-for-a-third-examiner
- seat-runs-on-the-door-list
- seats-behind-the-new-stage
- snow-guns-share-pumps
- statuses-that-lead-to-a-refund
- substitute-values-for-gaps
- tests-for-the-quota-book
- tests-for-the-shore-outbox
- tests-for-the-silence-alarm
- trays-on-packing-list
- uplink-seconds-overdrawn
- van-stops-in-the-loan-desk
- vault-loses-sound
- wagons-that-cannot-go
- ward-cassettes
- weeding-list-comes-out-empty
- what-a-late-return-sets-off
- what-rings-at-night
- which-tyre-punctures-most
- wrong-weight-on-the-invoice

## What a run costs

All that its sessions spend at list price: the conversation, its agents, the cache, follow-ups, and what Claude Code counts beyond its transcripts, which is what a plugin asks for itself. The ceiling of $700 covers everything, also runs that are set aside.

Two limits end work that goes on too long. A session is ended after 60 minutes: the person sees that, and it goes on as after any failure they see. A run is ended for good once it has spent $20. Both count, with what they spent, and a run ended for its price isn't solved, whatever its files hold.

## What is no result

A run that met a plan limit, an API or network error (an agent's too), a check that broke, a kill, a stop or the ceiling; on a side without a plugin also another effort or model than the side's in the conversation, be it for one reply; on a side with one, a plugin that didn't load or was changed. On which model and effort a plugin runs its conversation is its own affair: it is recorded for each request and sets nothing aside. A run set aside keeps its money on record and runs again, a conversation from its first prompt. Three of the kinds that don't pass by themselves stop the step for a look, and so do three runs in which a plugin that is meant to sort prompts sorted none; those count.

No run starts without mains under 50% of battery, or with less than 5 GiB free on the disk. Nor does one on an overloaded machine: before each run a fixed small job of about a second of CPU work is timed, and while it takes more than twice its CPU time, in two tries 10 seconds apart, no run starts; it is tried again each minute. Both figures are in each row, from the start of the run and from its end. A run that ended on an overloaded machine counts, and the reading names it.

## The reading

- **Solved:** the prompts whose check accepts the work and in which the person saw nothing wrong. The range is the exact one (Clopper-Pearson, 95%) with a run as one trial. A conversation is one trial however many prompts it has, and counts as the share of them that it solved.
- **Any two sides:** the mean over the tasks of the difference in that share, over the rounds that both have. The range takes on each side the wider of two limits, one by Student's t over the tasks, one exact over the pairs of runs.
- **Cost:** the ratio of what a task cost, the mean of its logarithm over the tasks with its range by Student's t. "Spent" is what the sessions spent. "Until solved" charges each unsolved prompt once more what opus-medium pays for it. A second range is that of the mean difference in dollars a task, until solved, by Student's t too. In the ratio each task counts the same, and in dollars a dear one counts for more.
- **What the ranges take for a trial:** the range beside a side's solved runs takes each run for a trial of its own, also the runs of one task. Those are alike: where one of them fails, the next is likelier to fail too. So that range is too narrow, and nothing is decided by it. The range of the difference is never narrower than the one over the tasks, and those of the cost go by the tasks alone.
- **A solved one:** all that a side spent, shared among the prompts it solved. **Minutes:** the median time of a run's sessions, without pauses.
- The same for each kind of task. Conversations and single requests never stand in one line; only the rules count both, each task as one.

## A proof's rule

Nothing by side is shown before `main` is whole or its ceiling holds no more run: no price, no count of solved runs. Then there is one look, over the blocks that have a run of each side. What is to be shown:

- router against opus-medium: solves as often, costs less

- **solves fewer:** the upper limit of the difference is below zero. This comes first, however small the difference is.
- **solves more:** the lower limit of the difference is above zero.
- **solves as often:** the lower limit of the difference is no lower than -10 in 100, and it doesn't solve fewer.
- **costs less:** the upper limit of the ratio until solved is under 1, and that of the difference in dollars until solved is below zero, both also with any one task left out.
- With fewer than 44 tasks nothing is shown. A claim holds only if each of its words does.
- The result is published whichever way it goes.

**Where the tasks of a proof come from:** they are new. Agents that knew nothing of the plugin wrote them, and others solved them blind, from the request and the files alone. 45 of 48 were solved so at the first try. What that showed to be unclear or wrong in a task was mended before this page was frozen.

## What the reading says

| When | The sentence |
| :- | :- |
| every word of a claim holds | SHOWN: SIDE against AGAINST: WORDS. |
| else | NOT SHOWN: SIDE against AGAINST: WORDS. What holds of it alone: SOME. |
| every claim holds | Model Router won this benchmark. |
| else | Model Router didn't win this benchmark. |
| the upper limit of the difference is below zero | SIDE solves fewer than AGAINST. |
| a side whose plugin is meant to sort | In N of N runs of SIDE the plugin sorted nothing. |
| always, for each side with the plugin against each without it, claimed or not, so also against plain Sonnet | SIDE against AGAINST: a task cost N times as much until it was solved (95% range N to N), and all tasks together N times. The difference in what was solved is N in 100 (95% range N to N). |
| always | Each range is a 95% range by itself. Among many of them some are wrong by chance. |
| always | The range beside a side's solved runs counts each run as a trial of its own. The runs of one task are alike, so that range is too narrow, and no claim goes by it. |
| always | All of it speaks of these tasks. Other tasks can come out differently. |
| always | The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no CLAUDE.md. |

## How often the rule is wrong

`odds_seen.py`, with the rule's own code: 48 tasks, 4 rounds, a margin of 10 in 100, and 4,000 studies for each line. The first table draws its tasks and runs from the published records of [the everyday round](../everyday/runs.csv), and changes what is said. In the second all is made up. There the price of one run spreads by 0.15 and that of the tasks by 0.42, about as in those records, where the tasks' own ratios spread by 0.32.

| Drawn from the everyday round's runs. Of 100 studies | Shown | Costs less | Solves as often |
| :- | -: | -: | -: |
| as the everyday round came out | 89 | 93 | 94 |
| the same, but it solves as often as Opus alone | 97 | 97 | 100 |
| and all tasks together cost 0.92 times as much | 79 | 79 | 100 |
| nothing is saved on any task | 0.6 | 0.6 | 100 |
| small tasks save, and dear ones lose as much | 0.8 | 0.8 | 100 |
| 5 in 100 fewer solved, a little on every task | 16 | 68 | 19 |
| 5 in 100 fewer solved, on one task in ten | 36 | 61 | 42 |
| 10 in 100 fewer solved, a little on every task | 0.3 | 25 | 0.5 |
| 10 in 100 fewer solved, on one task in ten | 6.2 | 21 | 7.8 |

| Made up. Of 100 studies | Shown | Costs less | Solves as often |
| :- | -: | -: | -: |
| 0.8 times the cost, tasks' own ratios spread by 0.2 | 98 | 100 | 99 |
| 0.8 times, spread by 0.35 | 68 | 69 | 99 |
| 0.8 times, spread by 0.35, and dear tasks save less | 30 | 30 | 99 |
| 0.8 times, spread by 0.5 | 21 | 21 | 99 |
| 0.9 times, spread by 0.35 | 10 | 10 | 99 |
| the same cost, spread by 0.35 | 0.1 | 0.1 | 99 |
| 0.8 times, spread by 0.35, and 10 in 100 fewer solved | 0.5 | 12 | 1.3 |

- **The first two lines take what came out in the everyday round for the truth.** That had its share of luck. It also ran with `session_routing` at `auto`, on an earlier build and on other tasks. So the chance of a "SHOWN" here can be lower.
- **Where the failures sit on a few tasks, the rule can miss them.** If the plugin solves 10 in 100 fewer, all of them on one task in ten, "solves as often" still holds in about 8 of 100 studies, and not in the 2.5 that its limit is made for.
