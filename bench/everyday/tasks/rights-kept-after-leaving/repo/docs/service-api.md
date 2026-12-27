# The service

Everybody outside this package uses `gatehouse.service.Gatehouse`. The names, arguments and results here are fixed.

```python
from gatehouse import snapshot
from gatehouse.service import Gatehouse

service = Gatehouse(snapshot.load("data"))
service.may("p-017", "read", "dam-drawings")
```

`Gatehouse(directory, clock=time.time, ttl=3600, size=50_000)`: `clock` is a function that gives the moment, in seconds.
`ttl` is the hour of [caching.md](caching.md).

## Questions

| Method | Gives |
| :-- | :-- |
| `role(person, folder)` | `"reader"`, `"editor"`, `"owner"` or `None` |
| `may(person, action, folder)` | Whether the person may `read`, `comment`, `write`, `delete` or `share` there |
| `groups_of(person)` | Every group that the person counts in, a sorted list |
| `people_in(group)` | Every person who counts in the group, a sorted list. Suspended people are still in it. |
| `who_may_open(folder)` | A dict of every person with a role on the folder to that role, in order of ids |

`who_may_open` and `role` always agree: a person is in the one with the role that the other gives, and isn't in it if
that is `None`. The mailer sends new drawings to whoever is in `who_may_open`, so a name that is there for too long gets
drawings that it shouldn't.

## Changes

| Method | Does |
| :-- | :-- |
| `join(person, group, until=None)` | Makes the person a member, until the moment `until` if there is one. For a member it sets the new end. |
| `leave(person, group)` | Ends a membership |
| `create_group(group, title)` | Makes an empty group |
| `delete_group(group)` | Deletes a group, but not a unit |
| `nest(child, parent)`, `unnest(child, parent)` | Puts a group into another, or takes it out |
| `grant(principal, folder, role)`, `revoke(principal, folder)` | A principal is `"group:<id>"` or `"person:<id>"` |
| `close(folder, closed=True)` | Closes a folder, or opens it with `False` |
| `suspend(person)`, `reinstate(person)` | |
| `sync(export)` | Takes over an export of the HR system and returns a report ([hr-sync.md](hr-sync.md)) |

What isn't there raises `gatehouse.errors.Unknown`, and what the rules don't allow raises `PolicyError`. Both leave
everything as it was. `service.audit` keeps the list of changes.

## Reads

`service.directory.reads` counts the reads of the directory since the start. The dashboards show it, and
[caching.md](caching.md) says what may add to it. A change that is written to `service.directory` itself, with its
`put_...` and `remove_...` methods, stands for one that somebody makes on the server, behind our back.

## Snapshots

`Directory.from_dict(data)` makes a directory from a dict with three parts, and `snapshot.load(folder)` from a folder
with a file for each:

```json
{
  "people": {"p-001": {"name": "Ada Example"}, "g-01": {"name": "Ben Example", "guest": true}},
  "groups": {
    "weir": {"title": "Weir at Low Mill", "members": {"p-001": null, "g-01": 1796058000}, "subgroups": ["divers"]},
    "divers": {"title": "Divers"}
  },
  "folders": {
    "weir-drawings": {"title": "Weir: drawings", "parent": null, "closed": false, "grants": {"group:weir": "editor"}}
  }
}
```

Beside a member is the moment at which the membership ends, or `null`. `guest`, `suspended`, `members`, `subgroups`,
`parent`, `closed` and `grants` can be left out.

## Logs

`python3 -m gatehouse replay LOG` plays a file with one call per line against a snapshot, with the clock of the log, and
prints every answer. The access log of the servers can be turned into such a file.

```json
{"at": 1796371200, "do": "role", "args": ["p-017", "dam-drawings"]}
{"at": 1796371260, "do": "leave", "args": ["p-017", "dam"]}
```
