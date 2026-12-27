"""The pump house, and how the guns share its water and its air. docs/pumphouse.md has the rules."""
import asyncio
from dataclasses import dataclass

from snowplant.errors import Closed, OutOfPatience, TooMuch


@dataclass(eq=False)
class _Request:
    who: str
    water: float
    air: float
    urgent: bool
    turn: asyncio.Future  # gets the grant, or the reason why there is none


class Grant:
    def __init__(self, house, who, water, air):
        self._house = house
        self.who, self.water, self.air = who, water, air
        self._out = True

    def give_back(self):
        if self._out:
            self._out = False
            self._house._came_back(self)


class PumpHouse:
    """What is out is counted when a request is served, not when its task goes on, so nobody can come in between."""

    def __init__(self, water, air):
        self._water, self._air = water, air
        self._water_out = self._air_out = 0
        self._line = []
        self._closed = False
        self._empty = asyncio.Event()

    @property
    def in_use(self):
        return self._water_out, self._air_out

    @property
    def waiting(self):
        return [request.who for request in self._line if not request.turn.done()]

    async def draw(self, who, water, air, urgent=False, patience=None):
        if self._closed:
            raise Closed(f"{who}: the pump house is closed")
        if water > self._water or air > self._air:
            raise _too_much(who, water, air)
        loop = asyncio.get_running_loop()
        request = _Request(who, water, air, urgent, loop.create_future())
        others = [n for n, one in enumerate(self._line) if not one.urgent]
        self._line.insert(others[0] if urgent and others else len(self._line), request)
        self._serve()
        timer = None
        if patience is not None and not request.turn.done():
            if patience > 0:
                timer = loop.call_later(patience, self._out_of_patience, request, patience)
            else:
                self._out_of_patience(request, patience)
        try:
            return await request.turn
        except asyncio.CancelledError:
            if not request.turn.cancelled() and request.turn.exception() is None:
                request.turn.result().give_back()  # it was served, but its task never heard of it
            self._serve()
            raise
        finally:
            if timer:
                timer.cancel()

    def resize(self, water=None, air=None):
        self._water = self._water if water is None else water
        self._air = self._air if air is None else air
        for request in self._line:
            if (request.water > self._water or request.air > self._air) and not request.turn.done():
                request.turn.set_exception(_too_much(request.who, request.water, request.air))
        self._serve()

    async def close(self):
        self._closed = True
        for request in self._line:
            if not request.turn.done():
                request.turn.set_exception(Closed(f"{request.who}: the pump house is closed"))
        self._line.clear()
        while self.in_use != (0, 0):
            self._empty.clear()
            await self._empty.wait()

    def _serve(self):
        """Gives what is free to the front of the line. Those whose turn is settled or cancelled leave it here."""
        while self._line:
            first = self._line[0]
            if not first.turn.done():
                if self._water_out + first.water > self._water or self._air_out + first.air > self._air:
                    return
                self._water_out += first.water
                self._air_out += first.air
                first.turn.set_result(Grant(self, first.who, first.water, first.air))
            self._line.pop(0)

    def _came_back(self, grant):
        self._water_out -= grant.water
        self._air_out -= grant.air
        self._serve()
        if self.in_use == (0, 0):
            self._empty.set()

    def _out_of_patience(self, request, patience):
        if not request.turn.done():
            request.turn.set_exception(OutOfPatience(f"{request.who} waited for {patience} s"))
            self._serve()


def _too_much(who, water, air):
    return TooMuch(f"{who} asks for {water} l/s and {air} m3/min")
