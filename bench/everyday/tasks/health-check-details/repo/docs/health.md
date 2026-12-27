# GET /health

What the answer looks like from the next release on. Agreed with operations on 24 November 2026, after the evening on which
the card terminals had been gone for two hours and `/health` still said `ok`.

Three read it: the load balancer every two seconds, the wallboard in the office, and `lanebook release` while it waits for a
new version. None of them sends a token, and anybody else can read it too.

## The answer

```json
{
  "status": "degraded",
  "version": "2.9.0",
  "checked_at": "2026-12-03T06:41:07Z",
  "dependencies": {
    "database": {"status": "limited", "required": true, "note": "timetable ends on 2026-12-06"},
    "turnstiles": {"status": "up", "required": true},
    "payments": {"status": "up", "required": true},
    "mail": {"status": "down", "required": false, "note": "ConnectionRefusedError"},
    "lockers": {"status": "off", "required": false}
  }
}
```

These are all the fields; the wallboard refuses others. `version` is `lanebook.__version__`, as it was before. `checked_at` is
the time by the app's clock at which the check began, in the form of all our times (`clock.stamp`). `dependencies` has an
entry for each dependency in the settings, with `required` as it stands there.

| `status` of a dependency | When | `note` |
| :-- | :-- | :-- |
| `up` | Its probe returned None | No such field |
| `limited` | Its probe returned a text | That text, cut to its first 80 characters |
| `down` | Its probe raised an exception | The name of the exception's class and nothing else. The message can hold an address or a password |
| `timeout` | Its probe hasn't returned within the dependency's `timeout_ms` | No such field |
| `off` | It has `"enabled": false` in the settings. Its probe isn't called | No such field |

| `status` of the whole | HTTP status | When |
| :-- | --: | :-- |
| `down` | 503 | A required dependency is `down` or at `timeout` |
| `degraded` | 200 | Otherwise, when any dependency is `limited`, `down` or at `timeout` |
| `ok` | 200 | Otherwise |

The load balancer goes by the HTTP status alone. So does a release: the new version is ready with its first 200, be it `ok`
or `degraded`. A release mustn't fail because the mail relay is away.

## Time

- The probes run at the same time, each with the limit of its own dependency, and the check waits for none of them beyond
  its limit. So it takes about as long as the longest `timeout_ms` at worst, however many of them hang.
- An answer is kept for 10 seconds by the app's clock, counted from the beginning of its check. While it's younger than that,
  every request gets the same answer, `checked_at` and HTTP status included, and no probe is called. Once it's 10 seconds
  old, the next request makes a new check.
- A probe that is still running from an earlier check isn't called a second time. Its dependency stays at `timeout` until it
  has come back. What it returns or raises that late is thrown away, and the next check calls it again.
- A probe that never comes back doesn't keep the process from ending. Otherwise a release would wait for it.
