"""A store: the log with the newest readings, and the segments with all the others."""
import json
from pathlib import Path

from swellbook.clocks import Clocks
from swellbook.errors import SwellbookError
from swellbook.files import replace
from swellbook.readings import Sent
from swellbook.store import segment
from swellbook.store.log import Log
from swellbook.store.merge import in_order, merged

LOG_HOLDS = 200
SEGMENTS = 8


class Store:
    def __init__(self, folder):
        self._folder = Path(folder)
        self._log = Log(self._folder / "log.txt")
        self.clocks = Clocks(self._folder / "clocks.json")
        state = self._folder / "state.json"
        self._state = json.loads(state.read_text()) if state.exists() else {"next": 1, "segment": 1}
        self._segments = [segment.Segment(path) for path in sorted((self._folder / "segments").glob("*.seg"))]

    # What changes the store.

    def take(self, one_pass):
        """Take in what a pass brought. Returns how many readings that were."""
        (self._folder / "segments").mkdir(parents=True, exist_ok=True)
        for buoy, setting, ahead in one_pass.clocks:
            self.clocks.learn(buoy, setting, ahead)
        for buoy, setting, *_ in one_pass.readings:
            if not self.clocks.knows(buoy, setting):
                raise SwellbookError(f"nobody told how far {buoy} is ahead since setting {setting}")
        first = self._state["next"]
        self._state["next"] += len(one_pass.readings)
        self._save_state()
        self.clocks.save()
        self._log.append(Sent(n, *reading) for n, reading in enumerate(one_pass.readings, first))
        if len(self._log) >= LOG_HOLDS:
            self._write_segment(self._recent())
            self._log.clear()
        if len(self._segments) > SEGMENTS:
            self.tidy()
        return len(one_pass.readings)

    def tidy(self):
        """Put all segments into one. Returns how many there were."""
        old = self._segments
        if len(old) > 1:
            self._segments = []
            self._write_segment(merged(old))
            for one in old:
                one.path.unlink()
        return len(old)

    def _write_segment(self, readings):
        path = self._folder / "segments" / f"{self._state['segment']:06}.seg"
        segment.write(path, readings)
        self._state["segment"] += 1
        self._save_state()
        self._segments.append(segment.Segment(path))

    def _save_state(self):
        replace(self._folder / "state.json", json.dumps(self._state) + "\n")

    # What only looks.

    def _recent(self):
        """The log goes by the clocks of the buoys, and a clock that was set back shows the same hour twice, so the readings are
        put in order by their time in UTC."""
        return in_order(map(self.clocks.corrected, self._log))

    def buoys(self):
        found = {reading.buoy for reading in self._recent()}
        return sorted(found.union(*(one.buoys() for one in self._segments)))

    def between(self, buoy, start, end):
        """The readings of a buoy from start up to and without end, in the order of their times."""
        recent = (reading for reading in self._recent() if reading.buoy == buoy and start <= reading.time < end)
        return merged([*(one.between(buoy, start, end) for one in self._segments), recent])

    def newest(self, buoy):
        """The last reading of a buoy."""
        found = [one.newest(buoy) for one in self._segments]
        found += [reading for reading in self._recent() if reading.buoy == buoy][-1:]
        return max((reading for reading in found if reading), key=lambda reading: (reading.time, reading.n))
