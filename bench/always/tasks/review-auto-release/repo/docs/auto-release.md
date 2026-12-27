# Automatic release

From release 3.4 on. Until now somebody looked at every single result before a ward could see it. Now the plain ones go out by themselves,
and people look at the others.

## 1. The queue

1.1. When the last result of a sample has come in, the sample goes into the queue. A minute after a run has ended the next one starts. It goes
through the samples in the queue, those that have waited longest first.

1.2. A run takes 199 samples at most. The list that it leaves for the printer has room for 200 lines, and the first is the heading.

1.3. A sample leaves the queue when it's decided. If something goes wrong with one, the error goes into the log and the sample stays in the
queue for the next run. The others of the run aren't affected.

1.4. Wherever a run writes down a time, it is the time at which the run started.

1.5. When a person was faster, which means that any result of the sample isn't `received` any more, the sample leaves the queue and its results
stay as they are.

## 2. What can go out

A result can go out when none of these is true. If one is, its name is the `reason`, and the first in this order counts:

| | Reason | When |
| :-- | :-- | :-- |
| 2.1 | `no-rule` | there is no rule for the test, neither a general one nor one for the ward |
| 2.2 | `flag` | the analyser put a flag on the result |
| 2.3 | `control` | the last control of this test on this analyser failed, or is older than 24 hours, or there is none |
| 2.4 | `no-number` | the value isn't a plain number: a word, or something like `<0.5` ([analysers.md](analysers.md)) |
| 2.5 | `critical` | the value is at a critical limit or beyond it |
| 2.6 | `range` | the value is below `low` or above `high` of the rule. Both limits themselves are fine |
| 2.7 | `change` | the value has changed too much since the last time (2.8) |

2.8. The last time is the newest earlier result of the same patient for the same test that is out, has a plain number and went out in the last
72 hours. When there is one, the two may differ by `delta` percent of the earlier one, and not by more. If the earlier one was 0,
any other value is too much. A rule with `delta` 0 is for tests that are expected to jump: nothing is compared.

## 3. One sample, one decision

The results of a sample go out together or not at all. If one of them is held, all of them are, so that a person sees the whole picture and the
ward doesn't get half of it. Those that could have gone have the reason `sample`.

## 4. The rules

`src/auto/rules.js` has a general rule for each test. A ward can have a rule of its own for a test. It replaces the values that it names and is
for the patients of that ward only. Dialysis, for example, sees potassium values every day that would alarm everybody elsewhere.

## 5. What goes out

A result that went out by itself is `auto-released` and has `auto` where the name of a person would be. In everything else it is a result like
those that a person released, and [results.md](results.md) holds for it in the same way.

## 6. The switch

Automatic release starts switched off. A laboratory lead can switch it on and off over the API. Anybody in the laboratory can see how it
stands. While it's off, no run begins and the queue waits. A run that has begun before goes on to its end. The laboratory works by hand
then, as it did before.
