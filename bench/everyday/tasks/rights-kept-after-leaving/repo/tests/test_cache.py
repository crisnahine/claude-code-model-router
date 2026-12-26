import unittest

from gatehouse.cache import TagCache
from tests.helpers import Clock


class Cache(unittest.TestCase):
    def setUp(self):
        self.clock, self.asked = Clock(), []
        self.cache = TagCache(self.clock, ttl=100, size=3)

    def ask(self, key, *tags):
        def work_out():
            self.asked.append(key)
            for tag in tags:
                self.cache.note(tag)
            return key.upper()
        return self.cache.get(key, work_out)

    def test_keeps(self):
        self.assertEqual([self.ask("a"), self.ask("a"), self.ask("b")], ["A", "A", "B"])
        self.assertEqual(self.asked, ["a", "b"])
        self.assertEqual((self.cache.hits, self.cache.misses), (1, 2))

    def test_drops_by_tag(self):
        self.ask("a", "red", "round")
        self.ask("b", "red")
        self.ask("c", "blue")
        self.assertEqual(self.cache.drop({"red", "green"}), 2)
        self.ask("a", "round")
        self.ask("c", "blue")
        self.assertEqual(self.asked, ["a", "b", "c", "a"])
        self.assertEqual(self.cache.drop({"red"}), 0)

    def test_grows_old(self):
        self.ask("a")
        self.clock.now += 100
        self.ask("a")
        self.assertEqual(self.asked, ["a", "a"])

    def test_an_end(self):
        end = self.clock.now + 10
        self.cache.get("a", lambda: self.cache.note_end(end))
        self.clock.now = end - 1
        self.cache.get("a", lambda: self.fail("asked too early"))
        self.clock.now = end
        self.assertEqual(self.cache.get("a", lambda: "new"), "new")

    def test_full(self):
        for key in "abcad":
            self.ask(key)
        self.assertEqual(len(self.cache), 3)
        self.ask("a")
        self.ask("b")
        self.assertEqual(self.asked, ["a", "b", "c", "d", "b"])

    def test_an_error_is_not_kept(self):
        with self.assertRaises(KeyError):
            self.cache.get("a", lambda: {}["nothing"])
        self.assertEqual((self.ask("a"), len(self.cache)), ("A", 1))


if __name__ == "__main__":
    unittest.main()
