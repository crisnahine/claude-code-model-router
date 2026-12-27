# Results

## 1. From the analyser to the ward

1.1. A sample is registered with the tests that were asked for. Each of them gives one result, and a second result for the same test
is refused.

1.2. A result has a status:

| Status | |
| :-- | :-- |
| `received` | it has come in, and nobody has decided yet |
| `held` | automatic release left it for a person, with a `reason` |
| `released` | a person released it |
| `auto-released` | automatic release did ([auto-release.md](auto-release.md)) |
| `corrected` | it was released, by whomever, and its value was changed later |

1.3. The last three are **out**: the ward sees them, with the value and the time at which they went out. A ward never sees anything of a
result that isn't out, not even that it exists.

## 2. Release and correction

2.1. A person in the laboratory can release a result that is `received` or `held`.

2.2. A result that is out can be corrected, whoever released it. The old value is kept in `history`, with who changed it and when. The time
at which the result went out stays.

2.3. The ward gets a notice for each result that goes out and for each correction.

## 3. Critical values

A result that is at a critical limit or beyond it goes on the phone list as soon as it comes in, whatever happens to it afterwards.
Somebody calls the ward. `src/tests.js` has the limits.

## 4. Figures

4.1. The daily figures count, for one day, the results that went out, with those that went out automatically on their own, and the results
that are held at the moment, by reason.

4.2. The waiting time of a result runs from the reception of the sample until the result went out. We give the median by test, in whole
minutes, over all results that went out on that day.
