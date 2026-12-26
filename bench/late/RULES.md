# The rules of the late-prompt test, fixed before the first paid run

`run.sh free` freezes this page, the code and the tasks. Each row carries the hash of this page and of the code. A change after `main` has begun is a new test, in a folder of its own. The rule is `rule.py`; the reading uses nothing else.

## The question

Is Sonnet 5.6 as right as Opus 5.6 on an ordinary, described prompt that comes late in a long conversation of about 100K tokens? Model Router's option `session_routing` keeps a conversation on Sonnet for such prompts, and every run so far was a fresh session with one prompt. Being right at the first answer comes first, cost second.

## What runs

- **Two base conversations**, a and b, each made once, on Sonnet 5.6, by two real prompts in one session. a: audit-retry-budgets, then research-superseded-notices. b: contract-renewals with every second contract folder, then reports-that-disagree. A base that holds less than 80,000 tokens gets the next prompt of this list, until it holds them: review-seeded-diff, wallet-race-in-payments, review-dispatch-change. A base over 150,000 tokens stops the step for a look.
- **One project.** The files of all these tasks lie in it from the start, each task in a folder of its own, under a name that says nothing about the answer. No check, no answer and no brief lies there.
- **Ten late prompts:** migrate-ledger-v3, migrate-logging-six-packages, httpkit-v2-six-services, config-service-timeouts, cachefix-stale-across-services, times-in-milliseconds, research-rolled-back-limits, finance-ledger-reconcile, vendor-fields-extract, licence-inventory.
- **40 runs:** each base is resumed as a separate copy with one late prompt, once on Sonnet and once on Opus. A pair is one task on one base. Every copy starts from the same saved files and the same saved conversation, in the same folder, one after another, so none sees what another did.
- **The prompt** is the task's own brief behind one sentence that names its folder. It is the same on both models. One prompt, one answer: no follow-up.
- **No plugin in any run**, no CLAUDE.md, no effort set, so both models are at medium. It is the model that is tested.

## Solved and missed

- **Solved:** the task's own check passes on its folder, and the session ended by itself with an answer.
- **Missed:** everything else, whatever the cause. A file written in the wrong folder is a miss, and so is a session that was still at work after 60 minutes or was ended near $6.
- **A run is repeated only after a technical failure.** It is set aside with its money on record, under one of these names. It is never repeated for its result.
  - The API: a plan limit or an overload (`limit`, `agent_limit`), the network (`network`), a refused login or account (`api_error`), a request refused with a 4xx error (`api_rejected`).
  - The session: it didn't begin (`no_start`), ended without a result line (`no_result`), or was killed or stopped from outside (`killed`, `stopped`).
  - The money: the ceiling of the whole test ended it (`ceiling`).
  - The test itself: a check that broke and gave no grade (`broken_check`), a crash of this harness (`crashed`), another model or effort than asked for (`wrong_model`, `wrong_effort`), a copy whose first request was under half the size of its base, so it didn't carry it (`not_the_base`), a prompt that makes a base and left no whole conversation (`base_cut`).
- A reply cut at the output limit, or a conversation that grew too long for the model, is a miss and no technical failure.

## The rule

A pair that Opus missed leaves both sides and is named in the result, whatever Sonnet did there. It is left out of `more` too. What follows counts the pairs that stay.

1. **PASS:** Sonnet solved every pair: 20 of 20.
2. **ONE MISS:** Sonnet missed one. Then `more` runs Sonnet once more on every pair that stays: 20 more runs, a step of its own. If none fails, it is a PASS AFTER ONE MISS. If one fails, it is a FAIL.
3. **FAIL:** Sonnet missed two or more pairs, or one task on both bases, where Opus solved them. Then the sorting needs a size limit: above it, a conversation goes to Opus.

- One look, after all 40 runs are in. Before that nothing by model is printed: no count of solved runs, no price, no time.
- `more` starts only after ONE MISS.
- The result is told whichever way it goes.

## What a pass shows, and what it doesn't

All at 95%, one-sided, by the exact (Clopper-Pearson) limit:

| Solved by Sonnet | rules out a failure rate above |
| :- | :- |
| 20 of 20 | 13.9% |
| 19 of 19, one pair out | 14.6% |
| 39 of 40, a pass after one miss | 11.3% |
| 40 of 40, which this rule never reaches, since 20 of 20 ends it | 7.2% |

How often the rule says what, for a true failure rate:

| Sonnet truly fails | passes at once | one miss | fails at once | passes in the end |
| :- | :- | :- | :- | :- |
| 1 in 100 | 81.8% | 16.5% | 1.7% | 95.3% |
| 2 in 100 | 66.8% | 27.2% | 6.0% | 85.0% |
| 5 in 100 | 35.8% | 37.7% | 26.4% | 49.4% |
| 10 in 100 | 12.2% | 27.0% | 60.8% | 15.4% |
| 14.5 in 100 | 4.4% | 14.8% | 80.9% | 5.0% |

- The figures take the runs as independent draws. They are ten tasks on two bases, so they hold for tasks like these and for no others.
- A pass is no proof that Sonnet is never worse. It allows a trial option.
- Solved means that the task's own check passes. It doesn't measure how good the code reads.
- Both bases were made by Sonnet, as `session_routing` would have it. A conversation that Opus had led may go another way.

## What the reading says

| When | The sentence |
| :- | :- |
| pass | PASS: late in a conversation of about N tokens, Sonnet 5.6 solved N of N ordinary prompts at the first answer. That rules out a failure rate above N% (95%, one-sided). |
| one miss | ONE MISS: Sonnet 5.6 solved N of N. The rule asks for N more Sonnet runs, and none of them may fail: run.sh more |
| pass after one miss | PASS AFTER ONE MISS: Sonnet 5.6 solved N of N, and then all N of N more. N of N in all rules out a failure rate above N% (95%, one-sided). |
| fail | FAIL: Sonnet 5.6 missed N of N prompts that Opus 5.6 solved on the same base. The sorting needs a size limit: above it, a conversation goes to Opus. |
| fail in more | FAIL: Sonnet 5.6 missed one of N prompts, and then N of N more. The sorting needs a size limit: above it, a conversation goes to Opus. |
| no pair stays | NO RESULT: Opus 5.6 missed every pair, so nothing is left to compare. |
| a pair is out | OUT: TASK on base BASE. Opus 5.6 missed it, so it counts on neither side. |
| always | Solved means the task's own check passes; it doesn't measure how good the code reads. |

## Money

$60 for the whole test, $6 a run, at list price. A session is ended a dollar before its limit, since one reply can cost that much. A run starts only if one and a half times its expected price is left.
