"""Who gets which hoist, and when. docs/hoists.md has the rules.

All that changes who has what happens without an `await` in between, so no two tasks ever see it half done. A vessel that waits
has a future. `_hand_out` gives it the hoist, and from that moment on the hoist is taken, whether the task has woken up yet or not.
Whoever is told of a hoist and doesn't use it gives it back in `_place`."""
import asyncio
import contextlib
import logging

from quaydesk.errors import AlreadyThere, Closed, GaveUp, TooHeavy

log = logging.getLogger(__name__)


class _Hoist:
    def __init__(self, name, tonnes):
        self.name = name
        self.tonnes = tonnes
        self.state = "free"
        self.vessel = None
        self.turns = 0  # since the last inspection


class _Place:
    """A place in the line. `hoist` is there once it has been given one."""

    def __init__(self, vessel, load, live, woken):
        self.vessel = vessel
        self.load = load
        self.live = live
        self.woken = woken
        self.hoist = None


class Hoists:
    def __init__(self, hoists, engineer, every=40, limit=600):
        self._hoists = [_Hoist(name, tonnes) for name, tonnes in hoists]
        self._engineer = engineer
        self._every = every
        self._limit = limit
        self._line = []
        self._there = set()  # vessels with a turn or a place in the line
        self._closed = False
        self._closing = []  # the futures of those who wait in close()
        self._inspections = set()  # the loop alone wouldn't keep these tasks alive

    @contextlib.asynccontextmanager
    async def turn(self, vessel, load, live=False, patience=None):
        if self._closed:
            raise Closed(vessel)
        if vessel in self._there:
            raise AlreadyThere(vessel)
        if all(load > hoist.tonnes for hoist in self._hoists):
            raise TooHeavy(vessel)
        self._there.add(vessel)
        try:
            hoist = await self._wait(vessel, load, live, patience)
            try:
                yield hoist.name
            finally:
                self._turn_over(hoist)
        finally:
            self._there.discard(vessel)

    def repaired(self, name):
        hoist = {hoist.name: hoist for hoist in self._hoists}[name]
        if hoist.state == "out":
            self._in_order(hoist)

    async def close(self):
        self._closed = True
        for place in self._line:
            if not place.woken.done():
                place.woken.set_exception(Closed(place.vessel))
        self._line = []
        over = asyncio.get_running_loop().create_future()
        self._closing.append(over)
        self._tell_closing()
        await over

    def status(self):
        return {"hoists": [{"name": hoist.name, "state": hoist.state, "vessel": hoist.vessel, "turns": hoist.turns} for hoist in self._hoists],
                "line": [place.vessel for place in self._line]}

    # The line

    async def _wait(self, vessel, load, live, patience):
        """The hoist for this vessel, once there is one."""
        loop = asyncio.get_running_loop()
        place = _Place(vessel, load, live, loop.create_future())
        behind = sum(other.live for other in self._line) if live else len(self._line)
        self._line.insert(behind, place)
        self._hand_out()
        timer = None if patience is None else loop.call_later(patience, self._give_up, place)
        try:
            await place.woken
        except asyncio.CancelledError:
            if place.hoist:
                self._release(place.hoist)
            elif place in self._line:
                self._line.remove(place)
            raise
        finally:
            if timer:
                timer.cancel()
        return place.hoist

    def _give_up(self, place):
        if not place.woken.done():
            self._line.remove(place)
            place.woken.set_exception(GaveUp(place.vessel))

    def _hand_out(self):
        for place in list(self._line):
            if place.woken.done():
                continue  # cancelled, and its task will take it out of the line
            fit = [hoist for hoist in self._hoists if hoist.state == "free" and place.load <= hoist.tonnes]
            if fit:
                hoist = min(fit, key=lambda hoist: hoist.tonnes)
                hoist.state, hoist.vessel = "lifting", place.vessel
                self._line.remove(place)
                place.hoist = hoist
                place.woken.set_result(None)

    # The hoists

    def _release(self, hoist):
        hoist.state, hoist.vessel = "free", None
        self._hand_out()
        self._tell_closing()

    def _turn_over(self, hoist):
        hoist.turns += 1
        if hoist.turns >= self._every and not self._closed:
            hoist.state, hoist.vessel = "inspection", None
            task = asyncio.get_running_loop().create_task(self._inspect(hoist))
            self._inspections.add(task)
            task.add_done_callback(self._inspections.discard)
        else:
            self._release(hoist)

    async def _inspect(self, hoist):
        try:
            await asyncio.wait_for(self._engineer.inspect(hoist.name), self._limit)
        except Exception as error:  # whatever it is, nobody has said that the hoist is good
            log.warning("%s is out of order: %r", hoist.name, error)
            hoist.state = "out"
            self._tell_closing()
        else:
            self._in_order(hoist)

    def _in_order(self, hoist):
        hoist.turns = 0
        self._release(hoist)

    def _tell_closing(self):
        if not self._closed or any(hoist.state in ("lifting", "inspection") for hoist in self._hoists):
            return
        for over in self._closing:
            if not over.done():
                over.set_result(None)
        self._closing = []
