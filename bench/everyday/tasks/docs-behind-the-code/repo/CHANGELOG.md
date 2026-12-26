# Changelog

What you will notice when you upgrade. Dates are those of the release.

## 3.6.2 (2026-11-19)

- `skerry check -` reads standard input again. It looked for a file of that name since 3.6.0.

## 3.6.1 (2026-10-28)

- A damaged object in the store is fetched again and no longer answered with a 502.

## 3.6.0 (2026-10-06)

- Time limits for a request are longer by default, since large wheels ran into the old one. You can change the limit
  without a restart now.
- More connections to the upstreams at a time, by default.
- `fetch.max_redirects` is new. Before, Skerry followed ten redirects and you couldn't change that.
- Old log files are kept for two weeks.

## 3.5.1 (2026-08-11)

- Fixed: after a reload, tokens from the old token file still worked.

## 3.5.0 (2026-07-21)

- `cache.ttl` is back to what it was before 3.3. A whole day was too long for people who publish several times a day.
- `access.networks` is called `access.allow` now, to go with `access.deny`. It takes several networks and holds the
  IPv6 loopback by default.
- `log.rotate` takes `never`, `daily` or `size`. Change `yes` to `daily` and `no` to `never`.
- MD5 and SHA-1 are gone from `cache.checksum`. BLAKE2b is new, and quicker on most machines.

## 3.4.0 (2026-05-05)

- `cache.offline` is new: serve what is there and ask no upstream.
- Uploads are gone, and `access.upload_token` with them. Hardly anybody used them, and they were the one way to write
  to the store from outside.
- A list of upstreams with the same prefix twice is an error.

## 3.3.0 (2026-03-10)

- `cache.ttl` is a day by default.
- `cache.low_water` is a percentage of `cache.max_size` now, not a size. Change your config file if you set it.
- `cache.clean_every` is called `cache.sweep_interval`, and a sweep runs more often.
- `server.base_url` is new, for a Skerry behind a proxy that changes the host name. The list of addresses at
  `/` uses it.
- Skerry refuses a `cache.max_object` that is more than `cache.max_size`.

## 3.2.0 (2026-01-20)

- `server.workers` follows the number of processors unless you set it. `server.threads_per_worker` did nothing useful
  and is gone.
- The cache may take up more room by default. Look at your disk before you upgrade.
- The metrics page listens where the proxy listens, unless you give it an address of its own.

## 3.1.0 (2025-11-04)

- Lines of the log can be JSON.
- An address that sends too many unknown tokens is shut out for a quarter of an hour.

## 3.0.0 (2025-09-16)

- `log.file` is called `log.path`. `server.daemon` is gone: let systemd do it.
- The name `server.bind`, which was replaced in 2.0, is an error now.
- Python 3.9 is the oldest that works.
