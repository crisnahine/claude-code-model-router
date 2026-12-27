# What the jobs offer

Other repositories call these: the web shop, the counter app and the scheduler. Each job is a module in `jobs/` with one function that they start from:

```python
load(env, root=None, environ=None)
```

`env` is `development`, `staging` or `production`. `root` is the folder with the config files, `config/` unless you name another. `environ` stands in for the environment variables, for tests. It returns an object with the methods below. Its other attributes are the job's own business. Money is a `decimal.Decimal` in pounds, times are `datetime` objects without a time zone, and seconds are a number, whole or not.

| Module | Method | Returns |
| :-- | :-- | :-- |
| `rates` | `quote(kg, size_cm, zone, extras=(), account=None)` | A dict with `currency`, `kg` and `total`. |
| | `chargeable_kg(kg, size_cm)` | The weight that we charge for. |
| | `zone_factor(zone)` | The zone's factor. |
| `sorting` | `chute(parcel)` | The chute's number. |
| | `wave(parcels)` | A list of `(ref, chute)`. |
| | `wave_starts(first, count)` | A list of times. |
| `notices` | `text(kind, values)`, `subject(kind, values)` | The text, filled in. |
| | `send_at(now)` | A time. |
| | `delays()` | A list of seconds. |
| | `message(kind, to, values, now)` | A dict, or None. |
| `intake` | `carrier(code)` | The carrier's name, or None. |
| | `collected_on(received)` | A date. |
| | `check(manifest, received, seen=None)` | A dict with `accepted`, `rejected` and `collected_on`. |
| `retention` | `expires(kind, created)` | A time, or None. |
| | `stage(record, now)` | `live`, `archive` or `delete`. |
| | `tonight(records, now)` | A list of batches. |
| | `pauses(batches)` | Seconds. |
| | `next_run(now)` | A time. |
| `billing` | `due_on(issued)` | A date. |
| | `discount(net)` | A percentage. |
| | `invoice(number, issued, lines)` | A dict, or None. |
| | `late_fee(total, due, today)` | An amount. |
| `tracking` | `request(carrier, ref)` | A dict with `url`, `headers` and `timeout`. |
| | `is_stale(state, seen_at, now)` | True or false. |
| | `alert_for(seen_at, now)` | An address, or None. |

`rates` raises `UnknownZone` and `UnknownExtra`, and `intake` raises `ManifestRefused`. Each names what is wrong. A config file that can't be used raises a `ConfigError` in `load()`.
