import asyncio
import unittest

from inkroom.saving import Saver, SheetClosed
from tests import clock
from tests.helpers import SlowArchive


class Saving(unittest.TestCase):
    def test_a_change_is_saved_after_the_delay(self):
        async def exam():
            archive = SlowArchive()
            saver = Saver(archive, delay=3)
            saver.change("a", "1", "one")
            await asyncio.sleep(1)
            saver.change("a", "2", "two")
            await asyncio.sleep(10)
            return archive

        archive = clock.run(exam())
        self.assertEqual([(3, "a")], archive.saves)
        self.assertEqual({"a": {"1": "one", "2": "two"}}, archive.sheets)

    def test_hand_in(self):
        async def exam():
            archive = SlowArchive()
            saver = Saver(archive)
            saver.change("a", "1", "one")
            self.assertEqual(1, await saver.hand_in("a"))
            with self.assertRaises(SheetClosed):
                saver.change("a", "1", "two")
            saver.change("b", "1", "still writing")
            self.assertEqual(0, await saver.hand_in("nobody"))
            return archive.saves, archive.sheets, round(asyncio.get_running_loop().time(), 1)

        self.assertEqual(([(0, "a")], {"a": {"1": "one"}}, 1), clock.run(exam()))

    def test_a_busy_archive_is_asked_again(self):
        async def exam():
            archive = SlowArchive(seconds=0, busy=(1, 2))
            saver = Saver(archive, delay=3)
            saver.change("a", "1", "one")
            await asyncio.sleep(20)
            return archive.saves

        self.assertEqual([(3, "a"), (4, "a"), (6, "a")], clock.run(exam()))

    def test_slots(self):
        async def exam():
            archive = SlowArchive(seconds=5)
            saver = Saver(archive, delay=1, slots=2)
            for candidate in "abcd":
                saver.change(candidate, "1", "one")
                await asyncio.sleep(0.5)
            await asyncio.sleep(20)
            return archive.saves

        self.assertEqual([(1, "a"), (1.5, "b"), (6, "c"), (6.5, "d")], clock.run(exam()))
