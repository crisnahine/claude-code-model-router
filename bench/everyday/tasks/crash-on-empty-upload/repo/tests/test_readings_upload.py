from tests.support import WorldCase

FILE = """meter,read_on,value,note
P-101,2026-10-31,1200.5,
W-102,2026-10-31,88.125,
P-101,2026-11-30,1311.25,window was open
W-102,2026-11-29,90,
"""


class ReadingsUpload(WorldCase):
    def values(self, meter):
        return [(r["read_on"], r["value"], r["replaced"]) for r in self.store.readings_of(meter, "2026-12-31")]

    def test_a_file(self):
        answer = self.send("readings", FILE)
        self.assertEqual(answer.payload, {"rows": 4, "first": "2026-10-31", "last": "2026-11-30"})
        self.assertEqual(self.values("P-101"), [("2026-10-31", 1200500, 0), ("2026-11-30", 1311250, 0)])
        self.assertEqual(self.log(), [("readings", "accepted", None, None, 4)])

    def test_a_file_from_a_spreadsheet(self):
        text = "\ufeffRead_On,Value,Read by,Meter\r\n2026-11-30,17,m.oke,P-103\r\n,,,\r\n2026-11-30,3.1, ,W-104\r\n,,,\r\n"
        answer = self.send("readings", text)
        self.assertEqual((answer.status, answer.payload["rows"]), (200, 2))
        self.assertEqual(self.values("W-104"), [("2026-11-30", 3100, 0)])

    def test_the_same_day_again(self):
        self.send("readings", FILE)
        self.send("readings", "meter,read_on,value\nP-101,2026-11-30,1310\n")
        self.assertEqual(self.values("P-101")[-1], ("2026-11-30", 1310000, 0))

    def test_a_new_meter_begins_at_zero(self):
        self.send("readings", FILE)
        later = "meter,read_on,value,note\nP-101,2026-12-01,2.5,{}\n"
        self.assertRefused(self.send("readings", later.format("")), 422, "bad_row", 2)
        self.assertEqual(self.send("readings", later.format("Replaced")).status, 200)
        self.assertEqual(self.values("P-101")[-1], ("2026-12-01", 2500, 1))

    def test_rows_that_can_not_be_right(self):
        for row in ("P-999,2026-11-30,5", ",2026-11-30,5", "P-101,30.11.2026,5", "P-101,2026-11-31,5", "P-101,2026-12-03,5",
                    "P-101,2026-11-30,5.1234", "P-101,2026-11-30,-5", "P-101,2026-11-30", "P-101,2026-11-30,\"1,200\""):
            with self.subTest(row):
                answer = self.send("readings", f"meter,read_on,value\nP-103,2026-11-30,7\n\n{row}\n")
                self.assertRefused(answer, 422, "bad_row", 4)
        self.assertEqual(self.values("P-103"), [])

    def test_two_readings_of_a_day(self):
        text = "meter,read_on,value\nP-103,2026-11-30,7\nP-103,2026-11-30,8\n"
        self.assertRefused(self.send("readings", text), 422, "bad_row", 3)

    def test_a_column_is_missing(self):
        answer = self.send("readings", "meter,value\nP-103,7\n")
        self.assertRefused(answer, 422, "wrong_header")
        self.assertIn("read_on", answer.payload["message"])
        self.assertEqual(self.log(), [("readings", "refused", "wrong_header", None, 0)])


class TheFile(WorldCase):
    def test_the_type(self):
        self.assertRefused(self.send("readings", FILE, media="application/pdf"), 415, "wrong_type")
        self.assertRefused(self.send("readings", FILE, media=None), 415, "wrong_type")
        self.assertEqual(self.send("readings", FILE, media="Text/CSV; charset=utf-8").status, 200)

    def test_the_size(self):
        self.assertRefused(self.send("readings", FILE + "\n" * 2 * 1024 * 1024), 413, "too_large")

    def test_the_encoding(self):
        self.assertRefused(self.send("readings", "meter,read_on,value,note\nP-101,2026-11-30,5,Küche\n".encode("latin-1")), 422, "not_utf8")

    def test_a_closed_site(self):
        self.assertRefused(self.send("readings", "meter,read_on,value\nP-201,2026-11-30,5\n", site="kiln"), 409, "site_closed")
        self.assertEqual(self.log("kiln"), [("readings", "refused", "site_closed", None, 0)])
        self.assertRefused(self.send("readings", FILE, site="barn"), 404, "unknown_site")

    def test_looking_alone(self):
        self.assertEqual(self.send("readings", FILE, query={"check": "1"}).payload["rows"], 4)
        self.assertRefused(self.send("readings", "meter\n1\n", query={"check": "1"}), 422, "wrong_header")
        self.assertEqual((self.log(), self.store.readings_in("mill", "2026-01-01", "2026-12-31")), ([], []))
