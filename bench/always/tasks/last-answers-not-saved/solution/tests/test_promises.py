"""The promises of docs/saving.md that only show when things happen at the same time."""
import asyncio
import unittest

from inkroom.saving import Saver
from tests import clock
from tests.helpers import SlowArchive


def at(times):
    """Runs functions at their times, each a pair of time and function."""
    async def go():
        for time, act in times:
            await asyncio.sleep(max(time - asyncio.get_running_loop().time(), 0))
            act()
    return go()


class SameTime(unittest.TestCase):
    def play(self, archive, *acts, slots=1, until=60):
        async def exam():
            saver = Saver(archive, delay=1, slots=slots)
            await at([(time, lambda act=act: act(saver)) for time, act in acts])
            await asyncio.sleep(until)

        clock.run(exam())
        return archive

    def test_a_change_during_a_save_is_in_the_next_one(self):
        archive = self.play(SlowArchive(seconds=4), (0, lambda s: s.change("a", "1", "one")), (3, lambda s: s.change("a", "1", "two")))
        self.assertEqual(([(1, "a"), (5, "a")], {"a": {"1": "two"}}), (archive.saves, archive.sheets))

    def test_others_use_the_slot_during_a_pause(self):
        archive = self.play(SlowArchive(seconds=1, busy=(1, 3)), (0, lambda s: s.change("a", "1", "one")), (0.5, lambda s: s.change("b", "1", "one")))
        self.assertEqual([(1, "a"), (2, "b"), (3, "a"), (6, "a")], archive.saves)

    def test_who_waited_longest_goes_first(self):
        archive = self.play(SlowArchive(seconds=4), (0, lambda s: s.change("a", "1", "one")), (1.5, lambda s: s.change("a", "2", "two")),
                            (2, lambda s: s.change("b", "1", "one")))
        self.assertEqual([(1, "a"), (5, "b"), (9, "a")], archive.saves)

    def test_a_caller_who_goes_away_changes_nothing(self):
        calls, back = [], []

        async def later(saver):
            back.append((await saver.hand_in("a"), round(asyncio.get_running_loop().time(), 1)))

        archive = self.play(SlowArchive(seconds=4), (0, lambda s: s.change("a", "1", "one")), (0.2, lambda s: s.change("b", "1", "one")),
                            (0.5, lambda s: calls.append(asyncio.ensure_future(s.hand_in("a")))), (1, lambda s: calls[0].cancel()),
                            (2, lambda s: calls.append(asyncio.ensure_future(later(s)))))
        self.assertEqual(([(0.5, "a"), (4.5, "b")], [(1, 4.5)]), (archive.saves, back))

    def test_close_saves_everything_and_leaves_no_task(self):
        async def exam():
            archive = SlowArchive(seconds=1, busy=(1,))
            saver = Saver(archive, delay=1, slots=2)
            saver.change("a", "1", "one")
            await asyncio.sleep(2.5)
            for candidate in "bcd":
                saver.change(candidate, "1", "one")
            await saver.close()
            return sorted(archive.sheets), round(asyncio.get_running_loop().time(), 1), len(asyncio.all_tasks())

        self.assertEqual((["a", "b", "c", "d"], 4.5, 1), clock.run(exam()))
