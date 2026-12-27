"""A small cache in the memory of one process, for things that are cheap to lose and asked for all the time.

The methods have the names that we know from the cache servers, so that a module can move from one to the other. It has
no serializer: what goes in is what comes out.
"""
import fnmatch
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, Iterable, List, Optional


class LocalCache:
    def __init__(self, most: int = 1000):
        self._most = most
        self._items: "OrderedDict[Any, tuple]" = OrderedDict()
        self._guard = threading.Lock()

    def get(self, key: Any, default: Any = None) -> Any:
        with self._guard:
            value, end = self._items.get(key, (default, None))
            if end is not None and end < time.monotonic():
                del self._items[key]
                return default
            return value

    def get_many(self, keys: Iterable[Any]) -> Dict[Any, Any]:
        return {key: self.get(key) for key in keys}

    def set(self, key: Any, value: Any, ttl: Optional[int] = None) -> None:
        with self._guard:
            self._items[key] = (value, time.monotonic() + ttl if ttl else None)
            self._items.move_to_end(key)
            while len(self._items) > self._most:
                self._items.popitem(last=False)

    def delete(self, *keys: Any) -> int:
        with self._guard:
            return sum(self._items.pop(key, None) is not None for key in keys)

    def keys(self, pattern: str = "*") -> List[Any]:
        with self._guard:
            return [key for key in self._items if fnmatch.fnmatch(str(key), pattern)]

    def delete_pattern(self, pattern: str) -> int:
        return self.delete(*self.keys(pattern))
