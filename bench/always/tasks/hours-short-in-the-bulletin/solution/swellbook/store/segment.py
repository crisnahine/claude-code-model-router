"""Segments: files of readings, by buoy and time, with an index. docs/store.md has the format."""
import json
from bisect import bisect_right
from functools import cached_property

from swellbook.files import replace
from swellbook.readings import Reading
from swellbook.store.merge import in_order

BLOCK = 32
FORMAT = 1


def write(path, readings):
    """Write the readings to a new segment. They have to come by buoy and time, and only once for each."""
    index, lines, size, last = [], [], 0, None
    for reading in readings:
        if last is not None and reading.key <= last.key:
            raise ValueError(f"{reading} can't come after {last} in a segment")
        if len(lines) % BLOCK == 0:
            index.append([*reading.key, size])
        lines.append("{1} {2} {0} {3} {4} {5}\n".format(*reading))
        size += len(lines[-1])
        last = reading
    header = {"format": FORMAT, "rows": len(lines), "first": index[0][:2], "last": list(last.key), "ordered": True, "index": index}
    replace(path, json.dumps(header) + "\n" + "".join(lines))


def _parse(line):
    buoy, time, n, *values = line.split()
    return Reading(int(n), buoy, int(time), *map(int, values))


class Segment:
    """A segment without `ordered` in its header was written when the rows still went by the clocks of the buoys. Its order, its
    index and its limits can't be trusted, so it is read as a whole and put in order in memory."""

    def __init__(self, path):
        self.path = path
        with path.open() as file:
            line = file.readline()
        header = json.loads(line)
        self._rows_at = len(line)
        self._ordered = header.get("ordered", False)
        self._first, self._last = tuple(header["first"]), tuple(header["last"])
        self._keys = [(buoy, time) for buoy, time, _ in header["index"]]
        self._offsets = [offset for _, _, offset in header["index"]]

    @cached_property
    def _put_in_order(self):
        return in_order(self._from_block(0))

    def __iter__(self):
        return self._from_block(0) if self._ordered else iter(self._put_in_order)

    def _from_block(self, block):
        with self.path.open() as file:
            file.seek(self._rows_at + self._offsets[block])
            for line in file:
                yield _parse(line)

    def _from(self, key):
        """The readings from `key` on, and maybe some before it."""
        if not self._ordered:
            return iter(self._put_in_order)
        return self._from_block(max(0, bisect_right(self._keys, key) - 1))

    def between(self, buoy, start, end):
        """The readings of a buoy from start up to and without end."""
        if self._ordered and (self._last < (buoy, start) or self._first >= (buoy, end)):
            return
        for reading in self._from((buoy, start)):
            if reading.key >= (buoy, end):
                return
            if reading.key >= (buoy, start):
                yield reading

    def newest(self, buoy):
        """The last reading of a buoy, or None."""
        found = None
        for reading in self._from((buoy, float("inf"))):
            if reading.buoy > buoy:
                break
            if reading.buoy == buoy:
                found = reading
        return found

    def buoys(self):
        """The buoys in this segment. A block's first reading is in the index, so only blocks where the buoy changes are read."""
        found = {buoy for buoy, _ in self._keys}
        ends = [buoy for buoy, _ in self._keys[1:]] + [None]
        for block, (buoy, _) in enumerate(self._keys):
            if ends[block] != buoy:
                rows = self._from_block(block)
                found.update(reading.buoy for reading, _ in zip(rows, range(BLOCK)))
        return found
