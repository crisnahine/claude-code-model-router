# Skerry

A caching proxy for package indexes. It stands between your build machines and the public indexes, keeps what they
fetch, and goes on serving it when an index is slow or down.

- One process and one folder on disk. No database.
- Any index that is a tree of files over HTTP: Python, npm, Debian and plain downloads.
- Tokens for the clients that need one, and networks for the rest.
- A config file that you can change under a running proxy.

## Start

```bash
pip install skerry
skerry check /etc/skerry/skerry.ini
skerry run
```

Then point a client at it:

```bash
pip install --index-url http://127.0.0.1:8480/pypi/ requests
```

## Read on

| Page | For |
| :-- | :-- |
| [docs/install.md](docs/install.md) | Packages, users and folders, and the first start |
| [docs/options.md](docs/options.md) | Every option of the config file |
| [docs/upstreams.md](docs/upstreams.md) | Which index serves which path |
| [docs/cache.md](docs/cache.md) | What is kept, for how long, and what goes first |
| [docs/access.md](docs/access.md) | Networks and tokens |
| [docs/operations.md](docs/operations.md) | Reloads, logs, metrics and what to do when it is slow |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Tests, style, and how the pages in docs/ are written |

Skerry needs Python 3.9 or later and nothing besides. It runs on Linux. macOS is good enough for working on it.
