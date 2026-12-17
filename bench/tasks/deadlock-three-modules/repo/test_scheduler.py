import unittest

from jobsched import Scheduler
from jobsched import handlers
from jobsched.errors import Fatal, Retry, Unknown


def make():
    s = Scheduler(["a", "b"])
    s.register_worker("w1", 2, 0)
    s.register_worker("w2", 3, 0)
    return s


class Queues(unittest.TestCase):
    def test_a_job_is_claimed_once_in_order(self):
        s = make()
        first, second = s.submit("a", "noop", {}, 0), s.submit("a", "noop", {}, 0)
        self.assertEqual(s.claim("a", "w1", 0)["id"], first)
        self.assertEqual(s.claim("a", "w2", 0)["id"], second)
        self.assertIsNone(s.claim("a", "w1", 0))

    def test_queues_are_separate(self):
        s = make()
        s.submit("b", "noop", {}, 0)
        self.assertIsNone(s.claim("a", "w1", 0))
        self.assertIsNotNone(s.claim("b", "w1", 0))

    def test_an_unknown_queue_or_kind_is_refused(self):
        s = make()
        with self.assertRaises(Unknown):
            s.submit("zzz", "noop", {}, 0)
        with self.assertRaises(Fatal):
            s.submit("a", "no-such-kind", {}, 0)

    def test_complete_charges_the_worker_rate(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        s.claim("a", "w2", 0)
        s.complete(job, "w2", 1)
        self.assertEqual(s.job(job)["state"], "done")
        self.assertEqual(s.entries()[0]["amount"], 3)
        self.assertEqual(s.ledger.balance("w2"), 3)
        self.assertEqual(s.worker_jobs("w2"), [])

    def test_complete_by_another_worker_is_refused(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 0)
        with self.assertRaises(Unknown):
            s.complete(job, "w2", 1)


class Failures(unittest.TestCase):
    def test_a_failed_job_waits_and_comes_back(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 0)
        s.fail(job, "w1", "boom", 10)
        self.assertEqual((s.job(job)["state"], s.job(job)["tries"], s.job(job)["run_at"]), ("queued", 1, 12))
        self.assertIsNone(s.claim("a", "w1", 11))
        self.assertEqual(s.claim("a", "w2", 12)["id"], job)

    def test_a_job_dies_after_three_failures_and_its_entry_is_void(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        now = 0
        for _ in range(3):
            now += 100
            s.claim("a", "w1", now)
            s.fail(job, "w1", "boom", now)
        self.assertEqual(s.job(job)["state"], "dead")
        self.assertEqual(s.entries()[0]["state"], "void")

    def test_a_fatal_failure_kills_at_once(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 0)
        s.fail(job, "w1", "bad input", 1, fatal=True)
        self.assertEqual(s.job(job)["state"], "dead")

    def test_a_handler_that_raises_retry_fails_the_job(self):
        s = make()
        job = s.submit("a", "flaky", {}, 0)
        self.assertEqual(s.run_one("a", "w1", 0), (job, None))
        self.assertEqual(s.job(job)["tries"], 1)


class Workers(unittest.TestCase):
    def test_a_silent_worker_is_reaped_and_its_job_requeued(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 0)
        s.heartbeat("w2", 40)
        self.assertEqual(s.reap(40), ["w1"])
        self.assertEqual((s.job(job)["state"], s.job(job)["tries"]), ("queued", 1))
        self.assertIsNone(s.worker_jobs("w1"))
        self.assertEqual(s.worker_jobs("w2"), [])

    def test_a_worker_that_is_heard_from_stays(self):
        s = make()
        s.heartbeat("w1", 30)
        s.heartbeat("w2", 30)
        self.assertEqual(s.reap(31), [])

    def test_unregister_closes_the_account(self):
        s = make()
        s.unregister_worker("w1")
        with self.assertRaises(Unknown):
            s.unregister_worker("w1")
        self.assertFalse(s.ledger.accounts["w1"]["open"])


class Billing(unittest.TestCase):
    def test_settle_prices_a_retried_job_at_the_current_rate(self):
        s = make()
        job = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 0)
        s.fail(job, "w1", "boom", 0)
        s.claim("a", "w2", 10)
        s.complete(job, "w2", 11)
        s.registry.workers["w2"]["rate"] = 5
        self.assertEqual(s.settle(20), 5)
        self.assertEqual(s.settle(21), 5)
        self.assertEqual(s.ledger.balance("w2"), 5)

    def test_compact_drops_the_entries_of_dead_jobs(self):
        s = make()
        dead = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 0)
        s.fail(dead, "w1", "bad", 1, fatal=True)
        ok = s.submit("a", "noop", {}, 0)
        s.claim("a", "w1", 2)
        s.complete(ok, "w1", 3)
        self.assertEqual(s.compact(), 1)
        self.assertEqual([e["job"] for e in s.entries()], [ok])


class Handlers(unittest.TestCase):
    def test_every_handler_runs_its_sample(self):
        s = make()
        for kind, module in sorted(handlers.HANDLERS.items()):
            with self.subTest(kind=kind):
                job = s.submit("a", kind, module.SAMPLE, 0)
                self.assertEqual(s.run_one("a", "w1", 0)[0], job)
                self.assertEqual(s.job(job)["state"], "done")


if __name__ == "__main__":
    unittest.main()
