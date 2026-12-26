# Moorings

Moorings is the software of Wexholm Ferry Lines: bookings, boarding, tide windows, invoices and notices for nine routes
and eleven terminals. Each of these is a service with its own process. They share one library and one way to be
configured.

## Layout

| Folder or file | What it holds |
| :-- | :-- |
| `moorings/conf/` | The new configuration loader (see `change/`) |
| `moorings/confload.py` | The old loader. Nothing imports it any more. It goes with release 3.0 |
| `moorings/services/` | The services, one module each, and what they share |
| `moorings/tools/` | Commands for whoever runs an installation |
| `config/` | The configuration that we ship |
| `docs/config/` | What the loader promises to those who write configuration and to those who read it in code |
| `docs/` | The rest of the documents |
| `change/` | What the author of the rewrite says about it |

## Running it

Python 3.9 or later, with no packages.

```
python3 -m unittest discover -s tests -t .
python3 -m moorings.tools.confshow booking --environment staging
python3 -m moorings.tools.confshow booking --set harbour.name=Wexholm
```

## Configuration, in short

A service reads six layers: `config/base.conf`, the file of the environment, the file of the service, `config/local.conf`,
environment variables, and what the caller sets. The terminals run the same release as the head office, but each has a
`local.conf` and shared files of its own. Those are not in this repository and we never see them. All we know of them
is that they keep to `docs/config/`. So what is written there is a promise, whether our own files make use of it or not.

- [The files](docs/config/files.md): the syntax, and including other files.
- [Layers](docs/config/layers.md): which files and variables count, and which wins.
- [References](docs/config/references.md): `${section.key}` and its relatives.
- [Values](docs/config/values.md): numbers, times, sizes, lists, paths.
- [Secrets](docs/config/secrets.md): passwords from files, and what is never shown.
- [In code](docs/config/in-code.md): `load`, `Config`, errors and `reload`.
- [What is not promised](docs/config/not-promised.md): what may differ from one release to the next.
