from tests.helpers import FRIDAY, MONDAY, TUESDAY, BoxCase


class Reminders(BoxCase):
    def setUp(self):
        super().setUp()
        self.boiler = self.note("Boiler", "Bleed it")
        self.pump = self.note("Pump")

    def test_each_is_given_once(self):
        self.ok("POST", f"/notes/{self.boiler}/reminders", {"due_at": TUESDAY}, "Perpetua")
        self.ok("POST", f"/notes/{self.pump}/reminders", {"due_at": FRIDAY})
        self.assertEqual(self.command("remind", now=MONDAY), (0, "", ""))
        self.assertEqual(self.command("remind", now=TUESDAY), (0, f"Perpetua\t{self.boiler}\tBoiler\n", ""))
        self.assertEqual(self.command("remind", now="2026-11-03T08:10:00Z"), (0, "", ""))
        self.assertEqual(self.command("remind", now=FRIDAY), (0, f"Ottilie\t{self.pump}\tPump\n", ""))

    def test_what_is_waiting(self):
        self.ok("POST", f"/notes/{self.boiler}/reminders", {"due_at": FRIDAY})
        note = self.ok("POST", f"/notes/{self.pump}/reminders", {"due_at": TUESDAY})
        self.assertEqual(note["reminders"], [{"person": "Ottilie", "due_at": TUESDAY, "sent_at": None}])
        self.assertEqual([row["title"] for row in self.ok("GET", "/reminders")], ["Pump", "Boiler"])
        self.command("remind", now=TUESDAY)
        self.assertEqual(self.ok("GET", "/reminders"), [{"note_id": self.boiler, "title": "Boiler", "due_at": FRIDAY}])

    def test_a_time_that_is_none(self):
        for due_at in ("tomorrow", "2026-11-03", "2026-11-31T08:00:00Z", 5, None):
            self.assertEqual(self.call("POST", f"/notes/{self.boiler}/reminders", {"due_at": due_at})[0], 400)
