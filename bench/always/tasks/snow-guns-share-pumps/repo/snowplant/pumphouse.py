"""The pump house, and how the guns share its water and its air. docs/pumphouse.md has the rules."""
import asyncio
from collections import deque

from snowplant.errors import Closed, OutOfPatience, TooMuch


class Supply:
    """One of the two things that the pump house gives, and the line of those who wait for it."""

    def __init__(self, size):
        self.size = size
        self.free = size
        self.line = deque()

    async def take(self, who, amount, urgent):
        if amount > self.free:
            turn = asyncio.get_running_loop().create_future()
            if urgent:
                self.line.appendleft((who, amount, turn))
            else:
                self.line.append((who, amount, turn))
            await turn
        self.free -= amount

    def put(self, amount):
        self.free += amount
        if self.line and self.line[0][1] <= self.free:
            _, _, turn = self.line.popleft()
            if not turn.done():
                turn.set_result(None)

    def resize(self, size):
        self.free += size - self.size
        self.size = size


class Grant:
    def __init__(self, house, who, water, air):
        self._house = house
        self.who, self.water, self.air = who, water, air

    def give_back(self):
        self._house.water.put(self.water)
        self._house.air.put(self.air)
        self._house.changed.set()


class PumpHouse:
    def __init__(self, water, air):
        self.water = Supply(water)
        self.air = Supply(air)
        self.closed = False
        self.changed = asyncio.Event()

    @property
    def in_use(self):
        return self.water.size - self.water.free, self.air.size - self.air.free

    @property
    def waiting(self):
        names = [who for who, _, _ in self.water.line] + [who for who, _, _ in self.air.line]
        return list(dict.fromkeys(names))

    async def draw(self, who, water, air, urgent=False, patience=None):
        if self.closed:
            raise Closed(f"{who}: the pump house is closed")
        if water > self.water.size or air > self.air.size:
            raise TooMuch(f"{who} asks for {water} l/s and {air} m3/min")
        try:
            await asyncio.wait_for(self._take_both(who, water, air, urgent), patience)
        except asyncio.TimeoutError:
            raise OutOfPatience(f"{who} waited for {patience} s") from None
        return Grant(self, who, water, air)

    async def _take_both(self, who, water, air, urgent):
        await self.water.take(who, water, urgent)
        await self.air.take(who, air, urgent)

    def resize(self, water=None, air=None):
        if water is not None:
            self.water.resize(water)
        if air is not None:
            self.air.resize(air)

    async def close(self):
        self.closed = True
        for supply in (self.water, self.air):
            while supply.line:
                who, _, turn = supply.line.popleft()
                if not turn.done():
                    turn.set_exception(Closed(f"{who}: the pump house is closed"))
        while self.in_use != (0, 0):
            self.changed.clear()
            await self.changed.wait()
