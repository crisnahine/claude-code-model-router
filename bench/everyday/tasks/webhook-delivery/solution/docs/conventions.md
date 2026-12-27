# Conventions

**Time.** Ask the app's clock (`clock.now()`, `clock.now_text()`), never `datetime.now()` or `time.time()`. Moments are in
UTC. As text, in the database and in JSON, they look like `2026-03-07T06:30:00.000Z`, always with three digits of
milliseconds, so they compare as text. Finer parts are cut off. A day without a time is `2026-03-07`.

**Money.** Whole pence in an `int`. In JSON: `{"amount": 4250, "currency": "GBP"}`. Text for people comes from
`money.text`.

**IDs.** `ids.next_id(db, prefix)`: a prefix and a number that counts up, so the order of the IDs is the order in which
things were made.

| Prefix | Thing |
| :-- | :-- |
| `MK-` | market |
| `TR-` | trader |
| `BK-` | booking |
| `IN-` | invoice |
| `ev_` | event |
| `nt_` | notice |
| `we_` | webhook endpoint |
| `wd_` | webhook delivery |

**JSON.** There are two ways to write it, both in jsonio.py.

- *Canonical*, for all that is hashed, signed or compared: UTF-8, the keys of every object sorted, no space after `,` and
  `:`, no line break at the end, and letters outside ASCII written as they are and not as `\u` escapes.
- *Readable*, for the answers of the API: indented, ASCII only.

**Errors.** A service raises one of errors.py, with a message a person can act on. A more exact `code` goes with it where
a caller would want to tell cases apart. A bug raises something else and isn't caught on the way.

**Style.** Lines of at most 120 characters. A module says at its top what it is for. Comments say why, not what.

**Tests.** `unittest`, in tests/. They go through `App`, with a `FixedClock` and with no network. tests/helpers.py has a
transport that answers what the test wants and keeps what it was sent.

**Versions.** Python 3.9, the standard library alone. A new dependency needs a decision in docs/decisions.md.
