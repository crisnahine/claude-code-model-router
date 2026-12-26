from .helpers import DAY, MINUTE, PostroomCase


class Records(PostroomCase):
    def setUp(self):
        super().setUp()
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(MINUTE)

    def test_history(self):
        self.post.order_shipped("jorun@example.org", "A-17", "P-1")
        self.post.work(MINUTE)
        self.assertEqual([(m["kind"], m["relay_id"]) for m in self.post.history("jorun@example.org")],
                         [("welcome", "msg_0001"), ("order_shipped", "msg_0002")])
        self.assertEqual(self.post.history("col@example.org"), [])

    def test_trace(self):
        made = self.post.trace(1)
        self.assertEqual((made["mail"]["state"], [m["id"] for m in made["relay"]]), ("sent", ["msg_0001"]))
        with self.assertRaisesRegex(ValueError, "no mail 7"):
            self.post.trace(7)

    def test_report(self):
        self.relay.down = True
        self.post.order_shipped("jorun@example.org", "A-17", "P-1")
        self.post.work(30 * MINUTE)
        made = self.post.report()
        self.assertEqual((made["sent"], made["waiting"], made["oldest_minutes"], made["buried"]), ({"welcome": 1}, 1, 30, {}))
        self.assertLess(made["workers"]["mail-1"], 60)

    def test_tidy(self):
        self.clock.sleep(89 * DAY)
        self.assertEqual(self.post.tidy(), 0)
        self.clock.sleep(2 * DAY)
        self.assertEqual(self.post.tidy(), 1)
        self.assertEqual(len(self.post.history("jorun@example.org")), 1)
        self.post.order_shipped("jorun@example.org", "A-17", "P-1")
        self.assertEqual([m["id"] for m in self.post.waiting()], [2])
