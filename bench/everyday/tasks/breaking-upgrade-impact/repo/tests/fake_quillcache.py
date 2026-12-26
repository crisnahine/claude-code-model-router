"""Stands in for quillcache in the tests: one dict, no server and no clock."""
import contextlib
import fnmatch
import sys
import types


class FakeCache:
    def __init__(self, url="", **options):
        self.options, self.items, self.ttls = options, {}, {}

    def get(self, key, default=None):
        return self.items.get(str(key), default)

    def get_many(self, keys):
        return {key: self.items.get(str(key)) for key in keys}

    def set(self, key, value, ttl=None, only_if_absent=False):
        if only_if_absent and str(key) in self.items:
            return False
        self.items[str(key)], self.ttls[str(key)] = value, ttl
        return True

    def set_many(self, mapping, ttl=None):
        for key, value in mapping.items():
            self.set(key, value, ttl)

    def get_or_set(self, key, build, ttl=None):
        if str(key) not in self.items:
            self.set(key, build(), ttl)
        return self.get(key)

    def delete(self, *keys):
        return sum(self.items.pop(str(key), None) is not None for key in keys)

    def delete_pattern(self, pattern):
        return self.delete(*self.keys(pattern))

    def exists(self, key):
        return str(key) in self.items

    def keys(self, pattern="*"):
        return [key for key in self.items if fnmatch.fnmatch(key, pattern)]

    def incr(self, key, by=1):
        self.items[str(key)] = self.items.get(str(key), 0) + by
        return self.items[str(key)]

    def decr(self, key, by=1):
        return self.incr(key, -by)

    def touch(self, key, ttl):
        return str(key) in self.items

    def ttl(self, key):
        return self.ttls.get(str(key))

    def expire_at(self, key, when):
        return str(key) in self.items

    def lock(self, name, timeout=10, blocking=True):
        return contextlib.nullcontext(True)

    def stats(self):
        return {"hits": 0, "misses": 0, "entries": len(self.items), "bytes": 0}


def cached(cache, seconds=None, key=None):
    return lambda fn: fn


def install():
    module = types.ModuleType("quillcache")
    module.connect, module.cached = FakeCache, cached
    module.hash_key = lambda *parts: "/".join(map(repr, parts))
    sys.modules["quillcache"] = module
