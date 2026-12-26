# References

A value can take in another one:

```
[database]
host = db.wexholm.example
name = moorings
url = postgres://${host}/${name}

[reports]
source = ${database.url}
folder = ${env:HOME}/reports
title = ${reports.heading:-Occupancy}
```

| Written | Becomes |
| :-- | :-- |
| `${section.key}` | The value of that key |
| `${key}`, without a dot | The value of `key` in the section of the key that the reference stands in |
| `${env:NAME}` | The environment variable `NAME` |
| `${...:-text}` | The same, but `text` when the key or variable isn't set. An empty value is set |
| `$$` | One `$` |

Every other `$` stays as it is.

- **References are filled in at the very end, when all six layers are on top of one another.** So a reference always gives
  the value that wins, wherever that comes from. When an operator starts a service with `--set database.host=db2`, then
  `database.url` and `reports.source` above name `db2`.
- References work in every layer, in what the caller sets too, and across layers.
- A value that a reference takes in can have references itself.
- A reference to something that isn't set, without a text for that case, is an error. So is a value that leads back to
  itself.
- The text of the other value is put in as it is. The content of a [secret file](secrets.md#from-a-file) is not searched for
  references.
