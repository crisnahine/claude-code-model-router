import asyncio

from quaydesk.errors import AlreadyThere, TooHeavy
from quaydesk.hoists import Hoists
from tests.helpers import FakeEngineer, LoopCase


class OneHoist(LoopCase):
    def setUp(self):
        self.engineer = FakeEngineer()
        self.hoists = Hoists([("north", 5)], self.engineer, every=3)
        self.went = []

    async def land(self, vessel, load=1, seconds=10):
        async with self.hoists.turn(vessel, load) as name:
            self.went.append((asyncio.get_running_loop().time(), vessel, name))
            await asyncio.sleep(seconds)

    def test_one_after_the_other(self):
        async def day():
            await asyncio.gather(self.land("SG-1"), self.land("SG-2", 5))
        self.run_loop(day())
        self.assertEqual(self.went, [(0, "SG-1", "north"), (10, "SG-2", "north")])

    def test_too_heavy(self):
        with self.assertRaises(TooHeavy):
            self.run_loop(self.land("SG-1", 5.1))

    def test_a_vessel_asks_once(self):
        async def day():
            first = asyncio.ensure_future(self.land("SG-1"))
            await asyncio.sleep(1)
            with self.assertRaises(AlreadyThere):
                await self.land("SG-1")
            await first
        self.run_loop(day())
        self.assertEqual(self.went, [(0, "SG-1", "north")])

    def test_an_inspection_when_it_is_due(self):
        async def day():
            await asyncio.gather(*[self.land(f"SG-{n}") for n in range(1, 5)])
        self.run_loop(day())
        self.assertEqual(self.engineer.calls, ["north"])
        self.assertEqual([at for at, _, _ in self.went], [0, 10, 20, 90])

    def test_the_status(self):
        async def day():
            both = asyncio.gather(self.land("SG-1"), self.land("SG-2"))
            await asyncio.sleep(1)
            self.assertEqual(self.hoists.status(), {
                "hoists": [{"name": "north", "state": "lifting", "vessel": "SG-1", "turns": 0}], "line": ["SG-2"]})
            await both
        self.run_loop(day())
