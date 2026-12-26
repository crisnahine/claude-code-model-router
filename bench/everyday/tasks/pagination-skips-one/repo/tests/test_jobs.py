from tests.support import YardCase


class Jobs(YardCase):
    def job(self, number):
        return self.api.get(f"jobs/{number}")

    def test_a_new_job(self):
        made = self.api.post("jobs", {"customer": 4, "boat": " Fair  Isle ", "work": "polish hull", "due": "2026-12-04"})
        job = self.job(made["number"])
        self.assertEqual((job["boat"], job["status"], job["opened"], job["due"]), ("Fair Isle", "open", "2026-11-13T09:20", "2026-12-04"))
        self.assertEqual((job["customer_name"], job["parts"]), ("Teun Zandt", []))

    def test_a_job_without_a_day(self):
        made = self.api.post("jobs", {"customer": 4, "boat": "Fair Isle", "work": "polish hull"})
        self.assertIsNone(self.job(made["number"])["due"])

    def test_jobs_that_make_no_sense(self):
        good = {"customer": 4, "boat": "Fair Isle", "work": "polish hull"}
        for change, status, code in (
                ({"customer": 9}, 404, "not_found"), ({"boat": " "}, 400, "bad_job"), ({"due": "4.12.2026"}, 400, "bad_day")):
            with self.subTest(change):
                self.assertRefused(status, code, self.api.post, "jobs", {**good, **change})
        self.assertRefused(400, "missing_field", self.api.post, "jobs", {"boat": "Fair Isle"})

    def test_the_way_of_a_job(self):
        self.api.post("jobs/12/status", {"status": "waiting"})
        self.api.post("jobs/12/status", {"status": "done"})
        self.assertEqual((self.job(12)["status"], self.job(12)["finished"]), ("done", "2026-11-13"))
        self.assertRefused(409, "conflict", self.api.post, "jobs/12/status", {"status": "open"})
        self.assertRefused(409, "conflict", self.api.post, "jobs/12/due", {"due": None})
        self.assertRefused(400, "bad_status", self.api.post, "jobs/14/status", {"status": "lost"})

    def test_another_day(self):
        self.api.post("jobs/13/due", {"due": "2026-12-01"})
        self.api.post("jobs/12/due", {"due": None})
        self.assertEqual([self.job(13)["due"], self.job(12)["due"]], ["2026-12-01", None])

    def test_hours_and_parts(self):
        self.api.post("jobs/12/hours", {"quarters": 3})
        self.api.post("jobs/12/hours", {"quarters": 2})
        self.api.post("jobs/12/parts", {"part": 51, "count": 1})
        self.api.post("jobs/12/parts", {"part": 51, "count": 1})
        self.assertEqual(self.job(12)["quarters"], 5)
        self.assertEqual(self.job(12)["parts"], [{"number": 51, "name": "Impeller 09-1027", "count": 2, "price": 3675}])
        self.assertEqual(self.api.get("parts/51")["stock"], 1)
        self.assertRefused(409, "conflict", self.api.post, "jobs/12/parts", {"part": 51, "count": 2})
        self.assertRefused(404, "not_found", self.api.post, "jobs/12/parts", {"part": 99, "count": 1})
        self.assertRefused(400, "bad_hours", self.api.post, "jobs/12/hours", {"quarters": 0})

    def test_addresses_that_are_not_there(self):
        for path in ("jobs/99", "jobs/x", "boats", "jobs/11/crew"):
            self.assertRefused(404, "not_found", self.api.get, path)
        self.assertRefused(404, "not_found", self.api.post, "jobs/11/crew", {})
