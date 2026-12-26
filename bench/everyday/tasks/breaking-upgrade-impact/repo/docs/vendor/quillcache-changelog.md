# Changelog

All notable changes to quillcache. Versions follow semantic versioning from 4.0 on, as well as we manage. The number in
front of an entry is its pull request.

## 5.2.1 (2026-10-22)

### Fixed

- **#779** `lock` with `wait=0` came back a tick late when the lock was taken.
- **#781** The type of a function under `cached` is kept, so type checkers see its arguments again.

## 5.2.0 (2026-09-30)

### Added

- **#768** `Cache.get_many` takes `missing=`, a value to put in for the keys that aren't there. Without it they are left
  out of the result, as since 4.0.
- **#770** `Pipeline.touch`.

### Changed

- **#773** `hash_key` is twice as fast on long parts. The same parts give the same text as before.
- **#774** `Cache.exists` asks the server once instead of twice.

## 5.1.0 (2026-07-14)

### Added

- **#740** `Cache.persist(key)` takes the end off an entry.
- **#744** `connect` reads its URL from `QUILLCACHE_URL` when it is called without one.

### Changed

- **#742** The longest `ttl` is 90 days now, 7,776,000 seconds, up from 30 (#710). Several people keep baskets and
  consents for a quarter, and the servers cope.

### Fixed

- **#747** `get_or_set` calls a build function that can do without arguments without any, as 3.x did. Since 4.4 (#691)
  it handed the key to every build function, which broke each `lambda:` out there. One that needs an argument still
  gets the key.
- **#749** A pipeline of more than 10,000 commands is sent in parts.

## 5.0.0 (2026-04-21)

The deprecations of 4.x are gone, and a few defaults are what they should have been from the start.

### Removed

- **#705** `Cache.delete_pattern`, deprecated since 4.0. Use `Cache.delete_matching`, which does the same.
- **#706** The name `seconds` for the lifetime in `cached`, deprecated since 4.1. The argument is called `ttl`. It is
  still the second one, so nothing changes for code that gives it by position.
- **#708** The `timeout` of `Cache.lock`, deprecated since 4.0, by name and by position. Say `expires=`. A lock without
  it is given back after 10 seconds, as ever. `blocking` stays.

### Changed

- **#701** The default `serializer` of a cache is `"json"`. It was `"pickle"`, which runs whatever a server hands it.
  The two serializers themselves are as they were: `"pickle"` takes nearly everything, and `"json"` takes `str`, `int`,
  `float`, `bool`, `None`, lists, and dicts with `str` keys, at any depth. For anything else, such as a tuple, a set, a
  `Decimal`, a date or an object of your own, it raises `SerializerError` when the value is written, whether that is by
  `set`, `set_many`, `get_or_set`, `cached` or a pipeline. Say `serializer="pickle"` to keep what you had.
- **#710** A `ttl` of more than 30 days raises `ValueError`, in every call that takes one. Entries that nobody
  remembers were the most common reason for a full server.
- **#714** A pipeline runs when you call `execute()`, and only then. Up to 4.x, one in a `with` block also ran by itself
  at the end of the block, even after half of it had failed. What hasn't been executed at the end of the block is
  dropped, with a warning.
- **#717** `Cache.expire_at` raises `ValueError` for a `datetime` without a time zone. It took such a time for UTC, and
  hardly anybody meant that.
- **#719** `Cache.delete` without a single key raises `TypeError`. It returned 0, and hid a good many forgotten
  arguments.
- **#721** A server older than 6.2 is refused when the first command is sent.

### Added

- **#724** `Cache.delete_matching(..., limit=)` stops after so many keys.
- **#729** `Cache.lock(..., renew=True)` keeps a lock for as long as the block runs.

## 4.4.1 (2026-02-10)

### Fixed

- **#697** `delete_matching` left out keys with a `[` in them.

## 4.4.0 (2026-01-27)

### Added

- **#690** `Cache.get_or_set(..., wait=)` lets one process build while the others wait.

### Changed

- **#691** `get_or_set` hands the key to the build function, so that one function can serve many keys.

### Fixed

- **#694** `execute()` on a pipeline with nothing in it no longer asks the server.

## 4.3.0 (2025-11-04)

### Added

- **#681** `connect(..., name=)`, which the server shows in its list of clients.

### Changed

- **#684** `Cache.keys` gives an iterator that asks the server for 500 keys at a time. It gave a list, for which a large
  server stood still for seconds. Write `list(cache.keys(...))` where you need one.
- **#688** `Cache.stats` gives a `Stats` object with attributes: `stats().hits`. `stats()["hits"]` works as before. It is
  no `dict` any longer, so it has no `items()` or `get()` and `json.dumps` refuses it. `stats().as_dict()` gives a
  plain one.

### Fixed

- **#686** A connection that the server closed is opened again without an error.

## 4.2.0 (2025-08-19)

### Changed

- **#662** `incr` starts a missing key at 0 again, as it did in 3.x. We went too far in #630: nearly every counter in the
  world begins that way. `decr` still raises, since a counter that goes down has to be filled first.

### Fixed

- **#665** `set_many` with an empty mapping no longer opens a connection.
- **#667** The pattern of `keys` may have a `]` in it.

## 4.1.0 (2025-06-10)

### Added

- **#641** `cached` works on methods. The instance isn't part of the key unless `key=` says so.
- **#643** `connect` can read a password from a file, with `password_file=`.

### Deprecated

- **#645** `cached(cache, seconds=...)`. The argument is called `ttl` now, like everywhere else. The old name works, with
  a warning, until 5.0.

## 4.0.1 (2025-04-08)

### Fixed

- **#640** The warning for `delete_pattern` named the wrong line.

## 4.0.0 (2025-03-25)

A release with breaking changes, the first in three years. Most of them turn a silent surprise into an error.

### Changed

- **#612** `ttl` is given by name in `set`, `set_many` and `get_or_set`, on a cache and in a pipeline. By position it
  raises `TypeError`, since too many people took the third argument of `set` for something else. `touch(key, ttl)`
  stays as it is: there it can't be anything else.
- **#615** `ttl=0` raises `ValueError`, in every call that takes a `ttl`. In 3.x it meant that the entry never ends. Leave
  the argument out for that, or pass `None`. The `default_ttl` of a cache isn't touched by this: 0 there is still no
  limit.
- **#618** `get_many` has only the keys in its result that were found. It had all of them, with `None` for those that
  weren't, and nobody could tell a missing entry from a stored `None`.
- **#621** `socket_timeout` is 2 seconds when it isn't given. There was no limit.
- **#624** A key has to be a `str`. 3.x made one out of whatever it got with `str()`, so `7` and `"7"` were the same
  entry. An `int`, a `UUID`, a tuple or anything else raises `TypeError`, alone, in a list of keys and as a key of the
  mapping in `set_many`. The parts of `hash_key` can still be anything.
- **#630** `incr` and `decr` raise `KeyError` for a key that isn't there. They started at 0.

### Deprecated

- **#627** `Cache.delete_pattern` is called `delete_matching`. The old name works, with a warning, until 5.0.
- **#633** The `timeout` of `lock`. It said how long the lock is held, and most people took it for how long to wait. There
  are two arguments now, `expires` and `wait`. `blocking=False` is the same as `wait=0`.
- **#636** The option `prefix` of `connect` is called `key_prefix`. The old name works, with a warning, until 6.0.

### Removed

- **#638** Python 3.7 and 3.8.
- **#639** The module `quillcache.compat`, left over from the move to 3.0.

## 3.8.2 (2025-02-11)

### Fixed

- **#603** `delete_pattern` on a server with more than a million keys no longer runs out of memory.

## 3.8.1 (2024-11-19)

### Fixed

- **#596** `cached` lost the docstring of its function.

## 3.8.0 (2024-09-03)

### Added

- **#580** `set(..., only_if_absent=True)`.
- **#584** `hash_key`, which makes one short key out of any number of parts.
- **#588** `Cache.expire_at`.

### Changed

- **#586** `serializer="json"` refuses what it can't give back the same way, such as a tuple, instead of quietly turning it
  into something else.
