# In code

```python
from moorings.conf import load

config = load("booking", environment="staging", required=("database.url",))
hold = config.get_duration("booking.hold", 900.0)
```

## `load(service, root="config", environment="production", environ=None, overrides=None, required=())`

Reads all [layers](layers.md) and gives a `Config`. `root` is the folder of `base.conf`. `environ` is `os.environ` unless a test
hands in another. A name in `required` that isn't set raises `MissingKey`.

## `Config`

- `get(name)` and its relatives in [Values](values.md) take the full name, `section.key`. With a second argument, that is what
  they give when the key isn't set, unchanged. Without it, a key that isn't set raises `MissingKey`.
- `name in config` says whether a key is set.
- `names()` gives the full names of all keys that are set.
- `section(name)` gives a new `dict` of the keys that are directly in that section, with their texts. The caller can change
  it, and the configuration doesn't change with it. A section that isn't there gives an empty one.
- `origin(name)` says where the value was set: `env/staging.conf:12`, with the path seen from the root, or
  `variable MOORINGS__DATABASE__HOST`, or `override`. For `+=`, that is the last line that added something.
- `describe()` gives `(name, text, origin)` for each key, with secrets [hidden](secrets.md#what-is-never-shown).

A key that comes [from a file](secrets.md#from-a-file) is set, like any other: `password` and `password_file` are both there, with
the same origin.

## Errors

All are `ConfigError`. Three have a second parent, and services catch them by it:

| Error | Also a | When |
| :-- | :-- | :-- |
| `MissingKey` | `KeyError` | A key that isn't set, without a default, or in `required` |
| `BadValue` | `ValueError` | A text that is not of the kind asked for |
| `FileProblem` | `OSError` | A file that has to be there and can't be read |

Mistakes in a file, such as a broken line or a circle of references, are plain `ConfigError`. `load` gives no `Config` then.

## Reloading

`reload()` reads all layers again: the files, the environment variables as they are now, and the same overrides and `required`.
It returns the set of names whose text is another one now, or that came or went.

- **All or nothing.** When anything is wrong, be it a file, a reference or a `required` key that isn't there any more, `reload`
  raises what `load` would raise. The `Config` then goes on with all of its old values, and no listener is called. A
  service lives through a mistake in a file, and keeps running on what it had until somebody puts it right.
- When all is well, the new values come in together. Another thread sees the old ones or the new ones, never a mixture
  within one call.
- After that, each listener that was added with `on_change(listener)` is called with the set of names, in the order in which
  they were added. When the set is empty, none is called. If a listener raises, that is logged and the others are still
  called.
