import unittest

from boxoffice import db, waiting


class MigrationTest(unittest.TestCase):
    def test_the_phone_list_moves_into_the_queue(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        db.migrate(conn, last=1)
        conn.execute("INSERT INTO performances VALUES (1, 'The Paper Lighthouse', '2026-12-04T19:30:00Z')")
        conn.executemany("INSERT INTO customers (id, name, email) VALUES (?, ?, ?)", [(1, "Ada", "a@x.example"), (2, "Ben", "b@x.example")])
        conn.executemany(
            "INSERT INTO waiting_list (performance_id, customer_id, party, noted_at) VALUES (1, ?, ?, ?)",
            [(1, 2, "2026-11-30T15:00:00Z"), (2, 4, "2026-11-30T09:00:00Z")],
        )
        db.migrate(conn)
        self.assertEqual([(e.customer_id, e.party, e.queued_at) for e in waiting.in_order(conn, 1)],
                         [(2, 4, "2026-11-30T09:00:00Z"), (1, 2, "2026-11-30T15:00:00Z")])
