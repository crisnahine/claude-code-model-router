# Reelroom

Radio Vennmoor has two channels, One and Two, and three recorders: `north`, `west` and `south`. Each recorder has a plan file in
`recorders/` that says what it records in a week. On Sunday night at 23:00 each of them fetches its file from here.

```bash
node bin/reelroom.js check recorders/*.plan     # is the form of the files right?
node bin/reelroom.js show recorders/north.plan  # what the recorder makes of its file
npm test
```

`check` knows nothing of programmes or of the policy. It finds a wrong word, a wrong time, and a recording that overlaps itself.

| Where | What it has |
| :-- | :-- |
| [docs/plan-files.md](docs/plan-files.md) | How a plan file is written and read. |
| [docs/recording-policy.md](docs/recording-policy.md) | What we record, how, and for how long we keep it. |
| [docs/agreements.md](docs/agreements.md) | What we have agreed on with others about recordings. |
| [docs/lines.md](docs/lines.md) | Which studio is on which recorder. |
| [plan/winter-2027.csv](plan/winter-2027.csv) | The programmes from 4 January 2027 on. |
| [plan/changes.md](plan/changes.md) | What has changed since that file was exported. |
| [plan/archive-series.txt](plan/archive-series.txt) | The series that the archive collects. |
| `plan/summer-2026.csv` | The programmes until 3 January 2027. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How we work on all of this. |
