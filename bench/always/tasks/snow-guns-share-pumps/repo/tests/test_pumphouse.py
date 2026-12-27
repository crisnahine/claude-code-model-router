import asyncio
import unittest

from snowplant.errors import Closed, OutOfPatience, TooMuch
from snowplant.pumphouse import PumpHouse
from tests.helpers import now, played, settle


class Drawing(unittest.TestCase):
    @played
    async def test_draw_and_give_back(self):
        house = PumpHouse(100, 50)
        grant = await house.draw("G01", 30, 9)
        self.assertEqual((grant.who, grant.water, grant.air), ("G01", 30, 9))
        self.assertEqual(house.in_use, (30, 9))
        grant.give_back()
        self.assertEqual(house.in_use, (0, 0))

    @played
    async def test_waiting_for_water(self):
        house = PumpHouse(100, 50)
        first = await house.draw("G01", 80, 9)
        second = asyncio.ensure_future(house.draw("G02", 30, 9))
        await settle()
        self.assertEqual(house.waiting, ["G02"])
        first.give_back()
        self.assertEqual((await second).who, "G02")
        self.assertEqual((house.in_use, house.waiting), ((30, 9), []))

    @played
    async def test_more_than_there_is(self):
        house = PumpHouse(100, 50)
        with self.assertRaises(TooMuch):
            await house.draw("G01", 101, 9)
        with self.assertRaises(TooMuch):
            await house.draw("G01", 10, 51)

    @played
    async def test_out_of_patience(self):
        house = PumpHouse(100, 50)
        await house.draw("G01", 100, 9)
        with self.assertRaises(OutOfPatience):
            await house.draw("G02", 30, 9, patience=20)
        self.assertAlmostEqual(now(), 20, places=3)

    @played
    async def test_resize(self):
        house = PumpHouse(100, 50)
        house.resize(water=60)
        with self.assertRaises(TooMuch):
            await house.draw("G01", 61, 9)
        house.resize(water=80, air=70)
        await house.draw("G01", 80, 70)


class Closing(unittest.TestCase):
    @played
    async def test_close(self):
        house = PumpHouse(100, 50)
        grant = await house.draw("G01", 100, 9)
        waits = asyncio.ensure_future(house.draw("G02", 30, 9))
        await settle()
        closing = asyncio.ensure_future(house.close())
        await settle()
        self.assertIsInstance(waits.exception(), Closed)
        self.assertFalse(closing.done())
        with self.assertRaises(Closed):
            await house.draw("G03", 1, 1)
        grant.give_back()
        await closing


if __name__ == "__main__":
    unittest.main()
