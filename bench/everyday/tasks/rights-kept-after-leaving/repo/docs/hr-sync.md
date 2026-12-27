# The export of the HR system

Every night at 02:30 the HR system sends its list of units, and the scheduler hands it to `Gatehouse.sync`. When `sync`
returns, all of it counts.

```json
{
  "as_of": "2026-12-01",
  "units": [
    {"id": "unit-field", "title": "Field work", "parent": null, "staff": ["p-003", "p-011"]},
    {"id": "unit-field-north", "title": "Field work, north", "parent": "unit-field", "staff": ["p-012"]}
  ]
}
```

1. The export has all units. A unit that Gatehouse doesn't know is created. One that isn't in the export any more is
   deleted, like any other group (rule 4.3 of [the access rules](access-rules.md)).
2. `parent` is the one unit that a unit is nested in, or `null` for a unit at the top. When that differs from what we
   have, the unit moves: out of the old one, if there was one, and into the new one, if there is one. Units that are
   nested in other groups, such as a project's, stay there.
3. `staff` has the ids of the unit's own members. Whoever isn't in it any more leaves. Whoever is in it is a member for
   good, also if a project lead had put them in for a while.
4. HR knows nothing of guests. A guest in a unit stays there.
5. Staff who are in no unit of the export have left the firm, or are away for long. They are suspended, and reinstated
   when a later export has them again. Staff who are in a unit of the export are reinstated even if somebody had
   suspended them by hand.
6. An id of a person whom we don't have is skipped. The report lists it, since the person is usually there the day
   after.

An export that contradicts itself, with a unit twice, a parent that isn't there or a circle, raises `SyncError` and
changes nothing.

## The report

| Field | Meaning |
| :-- | :-- |
| `as_of` | The export's date |
| `created`, `deleted`, `moved` | Ids of units |
| `joined`, `left` | How many members came and went |
| `suspended`, `reinstated` | Ids of people |
| `skipped` | Ids that we don't have |
