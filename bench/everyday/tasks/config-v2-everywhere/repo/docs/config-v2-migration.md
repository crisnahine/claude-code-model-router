# Moving a job to config v2

Config v2 is JSON, read by `confkit/v2.py`. The pilot, `jobs/tracking.py` with `config/tracking/`, has run on it since October. This is how the other six follow: `rates`, `sorting`, `notices`, `intake`, `retention` and `billing`. [config-v2-keys.md](config-v2-keys.md) lists every key of every job, and [config-v1.md](config-v1.md) says how v1 finds a value.

## The rule above the others

**A caller sees no change.** In `development`, `staging` and `production`, a job on v2 gives what it gave on v1, for every input. That holds even where v1's way of combining files gave a setting that the author of the file can't have meant. Move what is in force. We'll look at the odd ones later, one at a time, with the people who own them.

The names, arguments and results in [jobs.md](jobs.md) stay as they are.

## The files

`config/<job>/base.json`, `staging.json` and `production.json` take the place of the three INI files. There is no shared file any more. Each file starts like this:

```json
{
  "format": 2,
  "job": "rates",
```

The file for an environment goes over `base.json` like so:

- Objects merge key by key, at every depth.
- `null` takes a key away.
- Everything else, arrays too, replaces what was there.

This isn't how v1 did it, so an overlay can't be moved over line by line. Work out the settings in force on v1 for each environment, and write the overlay that leads to the same ones. How an overlay gets there is up to you: it may repeat a value that `base.json` has.

`development` has no file of its own, as before.

## The values

| What | In v2 |
| :-- | :-- |
| Keys | As the key list spells them. |
| Names that are data: zones, extras, carriers, accounts, chutes, kinds of record or notice, VAT rates | As the v1 file spells them, capitals and hyphens too. |
| Yes and no | `true` and `false`, but see [Switches](#switches). |
| Durations | A text with a whole number and a unit: `"250ms"`, `"90s"`, `"15m"`, `"36h"`, `"14d"`. Any unit will do that gives a whole number. |
| Money | A whole number of pence, in a key that ends in `_pence`. |
| Percentages and rates of tax | A whole number of basis points, hundredths of a percent, in a key that ends in `_bp`: 12.5 percent is 1250. |
| Sizes of files | A whole number of bytes, in a key that ends in `_bytes`. |
| Weights, factors and prices for a unit, such as a kilo | A decimal in quotes: `"0.385"`. A price for a unit can have parts of a penny, so it stays in pounds. |
| Other counts | A whole number. |
| Lists | An array of texts. |
| Environment variables | `"${NAME}"` for v1's `env:NAME`. |
| A dollar sign | `$$`, in every text. The loader turns it back into one `$`. |

Comments have no place in JSON, so they aren't carried over.

**Units.** A v1 number has no unit, and its name may not tell. The code that uses it does.

### No limit

Some v1 numbers use 0 for "no limit" or "for good". In v2 that is the text `"unlimited"`, for the keys that the key list marks "or unlimited". Other zeros are plain zeros: a grace time of 0 is no grace time at all.

In v2, 0 always is the number 0, for the marked keys too. A chute with a capacity of 0 takes no parcel, a kind that is kept for `"0d"` can go at once, and a maximum of 0 pence is 0 pence. So a job must tell 0 from `"unlimited"`.

### Switches

A v1 section with an `enabled` key becomes an object that is there when the feature is on and isn't there when it is off. `enabled` itself is gone. The key list marks such an object "switch". A rule of `sorting` that is off isn't in the array.

### Numbered sections

`[rule.1]`, `[rule.2]` and so on become an array, in the order in which the job goes through them on v1. An overlay replaces an array as a whole.

## The code

- `load()` calls `confkit.v2.load(job, env, root, environ)`, reads every key that the files hold, and ends with `cfg.done()`. So a file with a key too many, or with one missing, stops the job at the start and not in the middle of the night.
- **No defaults in the code.** A value that came from a default in the code, or from `defaults.ini`, is in `base.json` now, or in the overlay if it is in force in that environment alone. When a key is missing, `MissingKey` reaches the caller. Only what the key list calls a switch or optional may be absent.
- A job keeps its own checks on what a value may be, such as the names of the roundings, and raises `confkit.v2.ConfigError` where it raised v1's.
- **Capitals.** v2 leaves names as the file spells them. A lookup that didn't mind capitals on v1 still doesn't, however the file or the caller spells the name.
- `confkit/v2.py` is finished. Don't change it. The pilot isn't part of this move either.

## When all six have moved

Delete the v1 files of the jobs, `config/defaults.ini` and `confkit/v1.py`. Nothing imports `confkit.v1` after that. `docs/config-v1.md` stays, for whoever reads an old release.

**One exception: billing's INI files stay.** `tools/month_end.py` reads `config/billing/*.ini` with a parser of its own, and the accountants run a copy of it from another repository. Leave the three files and the tool as they are until finance has a new export. `jobs/billing.py` itself reads the JSON files alone. The `[export]` sections are for that tool and don't go into the JSON files.
