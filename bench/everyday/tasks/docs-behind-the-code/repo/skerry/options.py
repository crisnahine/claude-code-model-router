"""Every option that the config file can set, group by group.

config.py reads the file with this list. Bounds that need more than the option's own value are checked by the module that
uses them (`check` in cache.py and fetch.py).
"""
from dataclasses import dataclass
from typing import Optional

from skerry.kinds import (DAY, GIB, HOUR, MIB, MINUTE, SECOND, Choice, Count, Duration, Kind, Networks, Path, Port, Size,
                          Switch, Text)


@dataclass(frozen=True)
class Option:
    name: str
    kind: Kind
    default: object = None
    low: Optional[int] = None
    high: Optional[int] = None
    hidden: bool = False


OPTIONS = (
    Option("server.address", Text(), "127.0.0.1"),
    Option("server.port", Port(), 8480),
    Option("server.workers", Count(), low=1, high=64),
    Option("server.request_timeout", Duration(), 120 * SECOND, low=5 * SECOND, high=60 * MINUTE),
    Option("server.max_clients", Count(), 512, low=1),
    Option("server.base_url", Text()),

    Option("cache.path", Path(), "/var/cache/skerry"),
    Option("cache.max_size", Size(), 20 * GIB, low=1024 * MIB),
    Option("cache.max_object", Size(), 2048 * MIB, low=MIB),
    Option("cache.ttl", Duration(), 12 * HOUR, low=MINUTE, high=30 * DAY),
    Option("cache.negative_ttl", Duration(), 300 * SECOND, low=0),
    Option("cache.low_water", Count(), 90, low=50, high=99),
    Option("cache.sweep_interval", Duration(), 10 * MINUTE, low=60 * SECOND, high=24 * HOUR),
    Option("cache.checksum", Choice("sha256", "sha512", "blake2b"), "sha256"),
    Option("cache.offline", Switch(), False),
    Option("cache.trace_locks", Switch(), False, hidden=True),

    Option("fetch.timeout", Duration(), 30 * SECOND, low=SECOND),
    Option("fetch.connect_timeout", Duration(), 5 * SECOND, low=100, high=MINUTE),
    Option("fetch.retries", Count(), 3, low=0),
    Option("fetch.backoff", Duration(), 500, low=50, high=60 * SECOND),
    Option("fetch.pool_size", Count(), 16, low=1, high=128),
    Option("fetch.max_redirects", Count(), 5, low=0, high=20),
    Option("fetch.proxy", Text()),
    Option("fetch.user_agent", Text(), "skerry"),
    Option("fetch.verify_tls", Switch(), True),
    Option("fetch.fault_rate", Count(), 0, low=0, high=100, hidden=True),

    Option("access.allow", Networks(), ("127.0.0.1", "::1")),
    Option("access.deny", Networks(), ()),
    Option("access.token_file", Path()),
    Option("access.anonymous_read", Switch(), True),
    Option("access.max_failures", Count(), 10, low=1, high=100),

    Option("log.level", Choice("debug", "info", "warning", "error"), "info"),
    Option("log.format", Choice("plain", "json")),
    Option("log.path", Path()),
    Option("log.rotate", Choice("never", "daily", "size"), "daily"),
    Option("log.keep", Count(), 14, low=1, high=365),

    Option("metrics.enabled", Switch(), False),
    Option("metrics.address", Text()),
    Option("metrics.port", Port(), 9480),
)

BY_NAME = {option.name: option for option in OPTIONS}
