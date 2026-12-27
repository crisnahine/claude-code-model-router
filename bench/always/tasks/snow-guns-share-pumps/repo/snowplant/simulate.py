"""Plays the night of a plan with guns that aren't there."""
import asyncio

from snowplant import simclock
from snowplant.gun import Gun
from snowplant.night import Night
from snowplant.pumphouse import PumpHouse

OPENING, SHUTTING = 4, 43  # seconds


class Meter:
    """What really flows, whatever the pump house thinks is out."""

    def __init__(self):
        self.water = self.air = self.most_water = self.most_air = 0

    def add(self, water, air):
        self.water, self.air = self.water + water, self.air + air
        self.most_water, self.most_air = max(self.most_water, self.water), max(self.most_air, self.air)


class SimValve:
    def __init__(self, meter, water, air):
        self.meter, self.water, self.air = meter, water, air
        self.flows = False
        self.snow = []  # [from, until] of each time that it was open, in seconds

    async def open(self):
        self.flows = True
        self.meter.add(self.water, self.air)
        await asyncio.sleep(OPENING)
        self.snow.append([asyncio.get_running_loop().time(), None])

    async def shut(self):
        if self.snow and self.snow[-1][1] is None:
            self.snow[-1][1] = asyncio.get_running_loop().time()
        await asyncio.sleep(SHUTTING)
        if self.flows:
            self.flows = False
            self.meter.add(-self.water, -self.air)


async def _night(plan, meter, valves):
    house = PumpHouse(plan.house["water"], plan.house["air"])
    guns = []
    for name, gun in plan.guns.items():
        valves[name] = SimValve(meter, gun["water"], gun["air"])
        guns.append(Gun(name, house, valves[name], gun["water"], gun["air"], gun.get("urgent", False)))
    night = Night(house, guns, plan.runs)
    loop = asyncio.get_running_loop()
    for after, water, air in plan.pumps:
        loop.call_later(after, house.resize, water, air)
    going = asyncio.ensure_future(night.run())
    await asyncio.wait([going], timeout=plan.length * 60)
    await night.stop()
    return await going


def play(plan):
    """(how each run went, the valve of each gun, the meter)"""
    meter, valves = Meter(), {}
    return simclock.run(_night(plan, meter, valves)), valves, meter
