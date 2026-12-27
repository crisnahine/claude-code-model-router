"""The cache in front of the directory. docs/caching.md says what it has to do.

An entry carries tags: the names of what was read to work it out. When something changes, `drop` takes out the entries
that carry its tag. Entries can be nested: while `get` works out one, it may be asked for others."""
from collections import OrderedDict
from typing import Any, Callable, Dict, Hashable, Iterable, List, Set

Tag = Hashable


class _Entry:
    __slots__ = ("value", "tags", "until")

    def __init__(self, value: Any, tags: Set[Tag], until: float) -> None:
        self.value, self.tags, self.until = value, tags, until


class _Open:
    """An entry that is being worked out."""
    __slots__ = ("tags", "until")

    def __init__(self, until: float) -> None:
        self.tags: Set[Tag] = set()
        self.until = until

    def rests_on(self, tags: Iterable[Tag], until: float) -> None:
        self.tags.update(tags)
        self.until = min(self.until, until)


class TagCache:
    def __init__(self, clock: Callable[[], float], ttl: float, size: int) -> None:
        self._clock, self._ttl, self._size = clock, ttl, size
        self._entries: "OrderedDict[Hashable, _Entry]" = OrderedDict()
        self._by_tag: Dict[Tag, Set[Hashable]] = {}
        self._open: List[_Open] = []
        self.hits = self.misses = 0

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, key: Hashable, work_out: Callable[[], Any]) -> Any:
        """The value for `key`: the one we have, or else what `work_out` returns, which is kept."""
        now = self._clock()
        entry = self._entries.get(key)
        if entry is not None and now < entry.until:
            self.hits += 1
            self._entries.move_to_end(key)
            if self._open:  # the outer entry rests on this one, whether we had it or not
                self._open[-1].rests_on(entry.tags, entry.until)
            return entry.value
        self.misses += 1
        opened = _Open(now + self._ttl)
        self._open.append(opened)
        try:
            value = work_out()
        finally:
            self._open.pop()
        self._keep(key, _Entry(value, opened.tags, opened.until))
        if self._open:
            self._open[-1].rests_on(opened.tags, opened.until)
        return value

    def note(self, tag: Tag) -> None:
        """Says that the entry being worked out rests on what `tag` names."""
        if self._open:
            self._open[-1].tags.add(tag)

    def note_end(self, moment: float) -> None:
        """Says that the entry being worked out is right until `moment` at most."""
        if self._open:
            self._open[-1].until = min(self._open[-1].until, moment)

    def drop(self, tags: Iterable[Tag]) -> int:
        """Takes out every entry that carries one of the tags, and returns how many those were."""
        keys = {key for tag in tags for key in self._by_tag.get(tag, ())}
        for key in keys:
            self._take_out(key)
        return len(keys)

    def _keep(self, key: Hashable, entry: _Entry) -> None:
        if key in self._entries:
            self._take_out(key)
        self._entries[key] = entry
        for tag in entry.tags:
            self._by_tag.setdefault(tag, set()).add(key)
        while len(self._entries) > self._size:
            self._take_out(next(iter(self._entries)))

    def _take_out(self, key: Hashable) -> None:
        for tag in self._entries.pop(key).tags:
            keys = self._by_tag[tag]
            keys.discard(key)
            if not keys:
                del self._by_tag[tag]
