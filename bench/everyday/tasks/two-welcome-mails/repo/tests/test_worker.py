from .helpers import DAY, HOUR, MINUTE, PostroomCase


class Worker(PostroomCase):
    def test_a_new_customer_gets_the_welcome_mail(self):
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(MINUTE)
        self.assertEqual(self.subjects(), ["Welcome to Tansy & Rook, Jorun"])
        self.assertEqual((self.post.waiting(), self.post.ended()["sent"]), ([], 1))

    def test_more_mails_than_a_batch(self):
        for n in range(45):
            self.post.sign_up(f"c{n}@example.org", f"C{n}")
        self.post.work(5 * MINUTE)
        self.assertEqual([m["to"] for m in self.relay.accepted], [f"c{n}@example.org" for n in range(45)])

    def test_mail_that_comes_while_the_worker_runs(self):
        self.post.work(HOUR)
        self.post.sign_up("jorun@example.org", "Jorun")
        before = self.clock.now()
        self.post.work(MINUTE)
        self.assertLess(self.relay.accepted[0]["accepted_at"] - before, 61)

    def test_waits_longer_after_each_failed_try(self):
        self.relay.answers = [503, 500, 502]
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(5)
        self.assertEqual([(m["state"], m["tries"]) for m in self.post.waiting()], [("ready", 1)])
        self.post.work(5 * MINUTE)
        self.assertEqual([m["tries"] for m in self.post.waiting()], [2])
        self.post.work(30 * MINUTE)
        self.assertEqual(self.relay.accepted, [])
        self.post.work(5 * MINUTE)
        self.assertEqual(len(self.relay.accepted), 1)

    def test_waits_as_long_as_the_relay_asks(self):
        self.relay.answers = [(429, 900)]
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(14 * MINUTE)
        self.assertEqual(self.relay.accepted, [])
        self.post.work(3 * MINUTE)
        self.assertEqual(len(self.relay.accepted), 1)

    def test_buried_when_the_relay_stays_down(self):
        self.relay.down = True
        self.post.sign_up("jorun@example.org", "Jorun")
        for wait in (1, MINUTE, 5 * MINUTE, 30 * MINUTE, 2 * HOUR, 6 * HOUR, 12 * HOUR):
            self.clock.sleep(wait)
            self.post.work(MINUTE)
            self.assertEqual(self.post.buried(), [])
        self.clock.sleep(DAY)
        self.post.work(MINUTE)
        self.assertEqual([(m["email"], m["reason"]) for m in self.post.buried()], [("jorun@example.org", "tries used up")])

    def test_an_address_that_the_relay_never_takes(self):
        self.relay.never = {"nobody@example.org"}
        self.post.sign_up("nobody@example.org", "Nobody")
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(MINUTE)
        self.assertEqual([m["reason"] for m in self.post.buried()], ["relay said 422"])
        self.assertEqual(self.post.ended(), {"sent": 1, "buried": 1, "expired": 0, "skipped": 0})

    def test_the_next_worker_goes_on(self):
        self.relay.answers = [503]
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(5)
        self.open("mail-2").work(5 * MINUTE)
        self.assertEqual(len(self.relay.accepted), 1)
