# The files of the gateways

A gateway puts one JSON file into the inbox each night. The makers agreed on this form with us; Tallybook has no say in how
a gateway writes its files, only in what they hold.

```json
{
  "gateway": "RB-0093",
  "sent_at": "2026-11-03T01:12:40Z",
  "readings": [
    { "meter": 20418833, "at": "2026-11-03T00:00:00Z", "wh": 18250114 },
    { "meter": 20418840, "at": "2026-11-03T00:00:00Z", "wh": 71204, "replaces": 20377102 },
    { "meter": 20418851, "at": "2026-11-03T00:00:00Z", "wh": 903377, "note": "read by hand" }
  ]
}
```

| Field | What it holds |
| :-- | :-- |
| `gateway` | The gateway's name, a text |
| `sent_at` | When the file was written, in UTC |
| `readings` | A list with one entry for each reading |
| `meter` | The number on the meter's plate, a JSON number without decimals. It has up to 19 digits: 8 on the meters behind the Rebus gateways, 18 or 19 behind those of Tessaro |
| `at` | When the meter was read, in UTC |
| `wh` | The register at that moment, in whole watt-hours. Never more than 12 digits |
| `replaces` | Only there after a swap: the number of the meter that hung in this place before |
| `note` | Only there if the fitter left one: any text |

A file can have further fields. Tallybook passes over them.

The makers lay out their files as they like: Rebus on many lines, Tessaro on one, and the order of the fields differs too.

## What Tallybook refuses

A file that isn't as this page says stops the import with the name of the file and the number of the entry. Nothing is written
to the book then, not of the other files either.
