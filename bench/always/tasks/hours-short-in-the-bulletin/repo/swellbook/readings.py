"""The two forms of a reading: as a buoy sent it, and as we store it."""
from typing import NamedTuple


class Sent(NamedTuple):
    """`clock` is what the buoy's own clock showed, `setting` the number of times that this clock had been set."""
    n: int
    buoy: str
    setting: int
    clock: int
    wave: int
    gust: int
    pressure: int


class Reading(NamedTuple):
    """`time` is in UTC. `n` is the running number that the reading got when we received it."""
    n: int
    buoy: str
    time: int
    wave: int
    gust: int
    pressure: int

    @property
    def key(self):
        return self.buoy, self.time
