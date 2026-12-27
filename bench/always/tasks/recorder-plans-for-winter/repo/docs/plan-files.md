# Plan files

A plan file is read from top to bottom, a line at a time. Empty lines and everything from `#` on count for nothing.

```
set keep 30d

line N1
mon-fri 09:00-10:05 garden-hour
sat     23:30-01:00 last-dance    format=flac keep=90d

line N2
set format flac
sun     18:00-19:00 organ-loft
```

## Jobs

A job is `DAYS FROM-TO NAME`, and then settings if it needs any.

- `DAYS` is a day (`mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`), a span of days (`mon-fri`, and also `sat-mon`), several of both with commas
  (`mon,thu-sat`), or `daily`.
- The day is the one on which the recording begins.
- `FROM-TO` are times of the station's clock. If `TO` isn't later than `FROM`, the recording ends on the next day. `00:00-00:00` is a whole day.
- A name has small letters, digits and `-`. A recording that has different times on different days is several jobs with the same name.

All jobs belong to the `line` above them, which is the socket at the recorder.

## Settings

| Key | Values | If nobody says anything |
| :-- | :-- | :-- |
| `format` | `flac`, `opus96` | `opus96` |
| `keep` | a number of days such as `30d`, or `always` | `30d` |
| `copies` | `1`, `2` or `3` | `1` |

`set KEY VALUE` holds for all jobs below it. Above the first `line` it is for the whole file, and below a `line` it ends with the next `line`. A job's own
settings go before that.
