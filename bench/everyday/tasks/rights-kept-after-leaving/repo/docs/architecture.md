# Architecture

```
plan room, mailer, pages
          |
       service ---- policy (may this change be made?)
        |   |  \--- sync (the HR export)
        |   \------ changes (what does it touch?) --> cache
     resolver (who is in which group, who has which role)
        |
      cache
        |
     directory (one round trip per read)
```

| Module | What it does |
| :-- | :-- |
| `service` | The class that others call. Every change goes through it: first policy, then the directory, then the cache. |
| `resolver` | Works out groups and roles. It asks the cache, and the cache asks it for what isn't there. |
| `cache` | Keeps answers with their tags, for an hour at most. |
| `changes` | Which tags a change touches. |
| `directory` | People, groups, folders and grants, as they are stored. |
| `policy` | Which changes the rules allow. |
| `sync` | Takes over the HR export in one go. |
| `roles` | Reader, editor, owner. |
| `audit` | The list of changes. |
| `review` | Explains a right from the directory alone. |
| `digest` | Who gets the mail with new drawings. |
| `snapshot`, `replay`, `cli` | Files, logs and commands. |

A person's groups are found upwards, from the person's own groups to those that they are nested in. A group's people are
found downwards, from the group to those that are nested in it.
