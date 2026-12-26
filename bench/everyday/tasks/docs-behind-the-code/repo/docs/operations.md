# Operations

## A new config file

```bash
skerry check && sudo systemctl reload skerry
```

A reload reads the config file and the token file again. No request is cut off. Some options are read once, at start: the
sockets, the threads and the store aren't made anew in a running proxy. If you changed one of those, the log says so after
the reload:

```
2026-11-23 09:14:02,118 INFO    took over the new config; waiting for a restart: server.port
```

A config file with a fault changes nothing. The proxy goes on with the old one and logs what is wrong.

## The log

Every request is a line, with its status and size. Under systemd, the lines go to the journal:

```bash
journalctl -u skerry -f
```

If you would rather have files, give `log.path` a place that the user `skerry` can write to. Skerry starts new files by
itself, so leave `logrotate` out of it.

## Metrics

Point your monitoring at `/metrics` on the port for metrics. The counters start at zero with each start.

| Counter | Labels | Worth an alert |
| :-- | :-- | :-- |
| `skerry_requests_total` | `outcome`: hit, miss, failed, offline | `failed` over a few percent |
| `skerry_bytes_served_total` | | |
| `skerry_refused_total` | `reason` | `busy` at all |
| `skerry_swept_total` | | |

## It is slow

1. **Only for new packages?** Then it is the upstream, or the way there. Fetch the same address with `curl` on the machine
   that Skerry runs on.
2. **For all, with an idle processor?** Look for `reason="busy"` in the metrics. More clients at a time than
   `server.max_clients` get a 503, and those over the number of workers wait.
3. **For all, with a busy disk?** Is a sweep going on? A store on a network disk makes sweeps long.
4. **For large files alone?** A client on a slow line keeps a worker for as long as the download takes.

## It gives old versions

A package that was published a moment ago can be missing until the entry for it runs out. Wait, or delete the two files of
the path from the store. [cache.md](cache.md) says how long that can take and which options change it.

## Backups

There is nothing to back up but the config file, the upstreams and the tokens. A lost store fills up again.
