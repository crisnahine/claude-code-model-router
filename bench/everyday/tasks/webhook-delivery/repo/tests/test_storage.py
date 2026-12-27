import unittest

from stallbook.clock import FixedClock, from_text, to_text
from stallbook.config import from_environment
from stallbook.db import Database, migration_files
from stallbook.ids import looks_like_id, next_id
from stallbook.jsonio import canonical, readable


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.addCleanup(self.db.close)

    def test_migrations_are_numbered_one_by_one(self):
        numbers = [number for number, _ in migration_files()]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
        done = [row["number"] for row in self.db.all("SELECT number FROM schema_migrations ORDER BY number")]
        self.assertEqual(done, numbers)

    def test_a_transaction_joins_the_outer_one(self):
        with self.assertRaises(ZeroDivisionError):
            with self.db.transaction():
                with self.db.transaction():
                    next_id(self.db, "nt_")
                1 / 0
        with self.db.transaction():
            self.assertEqual(next_id(self.db, "nt_"), "nt_000001")
            self.assertEqual(next_id(self.db, "nt_"), "nt_000002")
        self.assertFalse(self.db.in_transaction)
        with self.assertRaises(RuntimeError):
            next_id(self.db, "nt_")

    def test_ids(self):
        self.assertTrue(looks_like_id("BK-000012", "BK-"))
        self.assertFalse(looks_like_id("BK-12", "BK-"))


class TextTest(unittest.TestCase):
    def test_time(self):
        clock = FixedClock("2026-03-07T06:30:00.250Z")
        clock.advance(microseconds=900)
        self.assertEqual(clock.now_text(), "2026-03-07T06:30:00.250Z")
        self.assertEqual(to_text(from_text("2026-12-31T23:59:59.999Z")), "2026-12-31T23:59:59.999Z")

    def test_json(self):
        value = {"town": "Zürich", "a": [1, {"c": None, "b": True}]}
        self.assertEqual(canonical(value), '{"a":[1,{"b":true,"c":null}],"town":"Zürich"}'.encode("utf-8"))
        self.assertIn(b"Z\\u00fcrich", readable(value))
        with self.assertRaises(ValueError):
            canonical({"rate": float("nan")})

    def test_settings(self):
        config = from_environment({"STALLBOOK_TOKENS": '{"x": ["Mina", "manager"]}', "STALLBOOK_PORT": "9000"})
        self.assertEqual((config.tokens, config.port, config.hold_minutes), ({"x": ("Mina", "manager")}, 9000, 30))
        with self.assertRaises(ValueError):
            from_environment({"STALLBOOK_TICK_SECONDS": "0"})


if __name__ == "__main__":
    unittest.main()
