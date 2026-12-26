# Gatehouse

Gatehouse decides who may open which folder of the plan room, where Orlestone Surveyors keep their drawings. People are in
groups, groups are nested in other groups, and folders have grants for groups and people. The plan room asks Gatehouse
some 300 times a second, and so do the mailer and the pages on which project leads look after their groups.

It needs Python 3.9 or later and nothing else.

```bash
python3 -m gatehouse role p-017 dam-drawings           # one answer, from the snapshot in data/
python3 -m gatehouse why p-017 dam-drawings            # each reason for it, straight from the directory
python3 -m gatehouse replay support/replays/weir.jsonl # plays a log of questions and changes
python3 -m unittest discover tests
```

| Where | What |
| :-- | :-- |
| `docs/access-rules.md` | Who may do what, and from when a change counts |
| `docs/caching.md` | What the cache has to do, and what a question may cost |
| `docs/service-api.md` | The class that others call, and the format of snapshots and logs |
| `docs/hr-sync.md` | The nightly export of the HR system |
| `docs/architecture.md` | Which module does what |
| `docs/operations.md` | Dashboards, alarms and what to do about them |
| `data/` | A snapshot of the directory, with made-up names, and two exports of the HR system that go with it |
| `support/` | What support passes on to us |
