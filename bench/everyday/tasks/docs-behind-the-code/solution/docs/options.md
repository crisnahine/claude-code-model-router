# Options

For Skerry 3.6.

Skerry reads one config file, `/etc/skerry/skerry.ini` unless you give `--config`. Every option has a default, so an
empty file works. An option is written under its group:

```ini
[cache]
path = /srv/skerry
```

The tables below call that option `cache.path`. Run `skerry check` after each change: it reads the file, lists all that
is wrong with it and starts nothing.

- [server](#server)
- [cache](#cache)
- [fetch](#fetch)
- [access](#access)
- [log](#log)
- [metrics](#metrics)
- [Old names](#old-names)
- [A sample](#a-sample)

## How values are written

| Type | Looks like |
| :-- | :-- |
| number | `8`, a whole number |
| size | `512MiB`: a whole number with `B`, `KiB`, `MiB` or `GiB` |
| duration | `90s`: a whole number with `ms`, `s`, `m`, `h` or `d` |
| yes/no | `yes` or `no` |
| choice | One of the words in the Limits column |
| text | Anything, up to the end of the line |
| path | A file or a folder, best given in full |
| list | Items with commas between them |

"Takes effect" says what it takes for a new value to be used. `reload` means that `skerry reload` is enough. For
`restart`, the proxy has to stop and start.

## server

Where Skerry listens and how much it takes on at a time. When clients wait in line although the machine is idle, look at
`server.workers` first.

| Option | Type | Default | Limits | Takes effect | What it does |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `server.address` | text | `127.0.0.1` | none | restart | The address to listen on. `0.0.0.0` is every IPv4 address of the machine. |
| `server.port` | number | `8480` | `1 to 65535` | restart | The port to listen on. |
| `server.workers` | number | `derived` | `1 to 64` | restart | How many threads answer requests. Unless you set it, two for each processor of the machine, but at most 32. |
| `server.request_timeout` | duration | `2m` | `5s to 1h` | reload | How long a client may keep Skerry waiting before it is cut off. |
| `server.max_clients` | number | `512` | `at least 1` | reload | How many requests may be open at a time. A client over that gets a 503. |
| `server.base_url` | text | none | none | restart | The address that clients use, for a Skerry behind another web server. The list at `/` has it in each line. Without it, the list has the host name that the client asked for. |

## cache

What Skerry keeps and for how long. It looks through the store every `cache.sweep_interval`, and once the store is larger
than `cache.max_size` it deletes what was used longest ago, until `cache.low_water` is reached.
[cache.md](cache.md) tells the whole story.

| Option | Type | Default | Limits | Takes effect | What it does |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `cache.path` | path | `/var/cache/skerry` | none | restart | The folder of the store. Skerry must be its only user. |
| `cache.max_size` | size | `20GiB` | `at least 1GiB` | reload | How large the store may grow before a sweep deletes from it. |
| `cache.max_object` | size | `2GiB` | `1MiB to cache.max_size` | reload | The largest object that is kept. A larger one is passed on to the client and forgotten. |
| `cache.ttl` | duration | `12h` | `1m to 30d` | reload | How long an object is served before the upstream is asked again. |
| `cache.negative_ttl` | duration | `5m` | `0 to cache.ttl` | reload | How long Skerry remembers that an upstream doesn't have something. |
| `cache.low_water` | number | `90` | `50 to 99` | reload | Where a sweep stops deleting, as a percentage of `cache.max_size`. |
| `cache.sweep_interval` | duration | `10m` | `1m to 1d` | reload | The time between two sweeps. |
| `cache.checksum` | choice | `sha256` | `one of: sha256, sha512, blake2b` | restart | How damage to a stored object is found. After a change, objects under the old checksum are fetched again. |
| `cache.offline` | yes/no | `no` | none | reload | Serve what is in the store, however old, and ask no upstream. |

## fetch

How Skerry gets what it doesn't have. An upstream that fails is tried again up to `fetch.retries` times, with a pause
that starts at `fetch.backoff` and doubles. Which upstream serves a path is in a file of its own, and
[upstreams.md](upstreams.md) describes it.

| Option | Type | Default | Limits | Takes effect | What it does |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `fetch.timeout` | duration | `30s` | `1s to server.request_timeout` | reload | How long an upstream may stay silent in one try. |
| `fetch.connect_timeout` | duration | `5s` | `100ms to 1m` | reload | How long it may take to reach an upstream. |
| `fetch.retries` | number | `3` | `0 to 8` | reload | Further tries after the first one. |
| `fetch.backoff` | duration | `500ms` | `50ms to 1m` | reload | The pause before the first further try. |
| `fetch.pool_size` | number | `16` | `1 to 128` | restart | How many requests may be open at the upstreams at a time. |
| `fetch.max_redirects` | number | `5` | `0 to 20` | reload | How many redirects of an upstream are followed in one try. |
| `fetch.proxy` | text | none | none | reload | The address of an HTTP proxy between Skerry and the upstreams. |
| `fetch.user_agent` | text | `skerry` | none | reload | What Skerry calls itself at the upstreams. |
| `fetch.verify_tls` | yes/no | `yes` | none | reload | Whether the certificate of an upstream is checked. Turn it off for a test alone. |

## access

Who may use the proxy. A client needs an address in `access.allow` that isn't in `access.deny`. Whether it also needs a
token is up to `access.anonymous_read`. [access.md](access.md) has examples.

| Option | Type | Default | Limits | Takes effect | What it does |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `access.allow` | list | `127.0.0.1, ::1` | none | reload | The addresses and networks whose clients are let in. |
| `access.deny` | list | none | none | reload | Addresses and networks that are kept out, even if they are let in elsewhere. |
| `access.token_file` | path | none | none | reload | The file with the tokens, one name and one token on each line. |
| `access.anonymous_read` | yes/no | `yes` | none | reload | Whether a client without a token may fetch anything. |
| `access.max_failures` | number | `10` | `1 to 100` | reload | How many unknown tokens an address may send before it is shut out for a quarter of an hour. |

## log

What Skerry writes down. Under systemd, leave `log.path` alone and read the lines with `journalctl -u skerry`. The options
for old files count only once `log.path` is set.

| Option | Type | Default | Limits | Takes effect | What it does |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `log.level` | choice | `info` | `one of: debug, info, warning, error` | reload | The least important lines that are still written. |
| `log.format` | choice | `plain` | `one of: plain, json` | reload | Lines for people, or an object on each line for a program. |
| `log.path` | path | none | none | restart | The file for the lines. Without one they go to standard error. |
| `log.rotate` | choice | `daily` | `one of: never, daily, size` | reload | When a new file is started: never, each night, or once the file is full. |
| `log.keep` | number | `14` | `1 to 365` | reload | How many old files are kept. |

## metrics

A page of counters for a monitoring system, at `/metrics`. It has a port of its own, so that a firewall can keep it from
the clients.

| Option | Type | Default | Limits | Takes effect | What it does |
| :-- | :-- | :-- | :-- | :-- | :-- |
| `metrics.enabled` | yes/no | `no` | none | restart | Whether there is a page of counters at all. |
| `metrics.address` | text | `derived` | none | restart | The address that the page listens on. Unless you set it, that of `server.address`. |
| `metrics.port` | number | `9480` | `1 to 65535` | restart | The port of the page. |

## Old names

A config file from an earlier release may have these. Skerry gives a warning for each one that it finds and goes on.

| Old name | Now | Since |
| :-- | :-- | :-- |
| `cache.dir` | `cache.path` | 2.4 |
| `log.file` | `log.path` | 3.0 |
| `server.daemon` | removed | 3.0 |
| `server.threads_per_worker` | removed | 3.2 |
| `cache.clean_every` | `cache.sweep_interval` | 3.3 |
| `access.upload_token` | removed | 3.4 |
| `access.networks` | `access.allow` | 3.5 |

## A sample

A Skerry for some forty build machines in one network, with a disk of its own:

```ini
[server]
address = 0.0.0.0
workers = 24
request_timeout = 5m

[cache]
path = /srv/skerry
max_size = 400GiB
max_object = 6GiB
ttl = 6h
sweep_interval = 30m

[fetch]
timeout = 45s
retries = 5

[access]
allow = 10.20.0.0/16
token_file = /etc/skerry/tokens

[log]
format = json
path = /var/log/skerry/skerry.log
keep = 30

[metrics]
enabled = yes
address = 127.0.0.1
```
