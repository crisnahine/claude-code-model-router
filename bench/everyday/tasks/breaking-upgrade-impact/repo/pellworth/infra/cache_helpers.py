"""What we do with a cache in more than one place."""
from typing import Any, Callable, Dict, Iterable, List, Optional, TypeVar

T = TypeVar("T")


def remember(cache, key: str, build: Callable[[], T], ttl: Optional[int] = None) -> T:
    """The cached value, or a new one from `build` that is kept for next time. A None is never kept."""
    value = cache.get(key)
    if value is None:
        value = build()
        if value is not None:
            cache.set(key, value, ttl=ttl)
    return value


def drop(cache, keys: Iterable[str]) -> int:
    """Forget these keys, and say how many of them there were."""
    keys = list(keys)
    if not keys:
        return 0
    return cache.delete(*keys)


def once(cache, name: str, seconds: int) -> bool:
    """True for the first caller in so many seconds, False for the others."""
    return cache.set(f"once:{name}", 1, ttl=seconds, only_if_absent=True)


def counts(cache, keys: List[str]) -> Dict[str, int]:
    """Counters by key, with 0 for one that nobody has raised yet."""
    found = cache.get_many(keys)
    return {key: found.get(key) or 0 for key in keys}


def in_parts(items: List[Any], size: int) -> Iterable[List[Any]]:
    for start in range(0, len(items), size):
        yield items[start:start + size]
