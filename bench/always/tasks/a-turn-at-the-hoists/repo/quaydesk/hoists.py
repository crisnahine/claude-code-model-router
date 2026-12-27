"""Who gets the hoist, and when."""
import asyncio
import contextlib

from quaydesk.errors import AlreadyThere, Closed, TooHeavy


class Hoists:
    """The one hoist of the quay. The first in the list, if there are more."""

    def __init__(self, hoists, engineer, every=40, limit=600):
        self.name, self.tonnes = hoists[0]
        self.engineer = engineer
        self.every = every
        self.limit = limit
        self.turns = 0
        self.vessel = None
        self.line = []
        self.closed = False
        self._lock = None

    def _free(self):
        # A lock belongs to the loop that it is made in, and there is none yet when app.py makes us.
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    @contextlib.asynccontextmanager
    async def turn(self, vessel, load, live=False, patience=None):
        if self.closed:
            raise Closed(vessel)
        if vessel == self.vessel or vessel in self.line:
            raise AlreadyThere(vessel)
        if load > self.tonnes:
            raise TooHeavy(vessel)
        self.line.append(vessel)
        async with self._free():
            self.line.remove(vessel)
            self.vessel = vessel
            yield self.name
            self.vessel = None
            self.turns += 1
            if self.turns == self.every:
                await asyncio.wait_for(self.engineer.inspect(self.name), self.limit)
                self.turns = 0

    def repaired(self, name):
        self.turns = 0

    async def close(self):
        self.closed = True
        async with self._free():
            pass

    def status(self):
        state = "lifting" if self.vessel else "inspection" if self._free().locked() else "free"
        return {"hoists": [{"name": self.name, "state": state, "vessel": self.vessel, "turns": self.turns}], "line": list(self.line)}
