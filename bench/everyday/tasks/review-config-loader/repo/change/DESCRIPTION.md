# A new configuration loader

Author: Ruben Aldersey. For: release 2.0.

This replaces `moorings/confload.py` by the package `moorings/conf/`, as decided in
`docs/decisions/0011-a-new-loader.md`. The calls are the same, and `docs/config/` is unchanged and still holds.

## What is new

| Module | Does |
| :-- | :-- |
| `conf/syntax.py` | Turns the text of one file into statements |
| `conf/files.py` | Reads a file with all that it includes, and gives the settings of one layer |
| `conf/layers.py` | The other layers, and putting them on top of one another |
| `conf/references.py` | Fills in `${...}` |
| `conf/secrets.py` | Which keys are secrets, and passwords from files |
| `conf/values.py` | Numbers, durations, sizes, lists |
| `conf/config.py` | `Config`, with `reload` |
| `conf/loader.py` | `load` |

In `moorings/services/` and `moorings/tools/` only the import changed: `from moorings.conf import ...` in place of
`from moorings.confload import ...`. Nothing imports `confload.py` any more. It stays for one release, to compare.

## Tried

- `tests/test_conf.py` runs the same tests on both loaders. They are green.
- For all services and all environments, `describe()` of the two loaders on our own `config/` gives the same.
