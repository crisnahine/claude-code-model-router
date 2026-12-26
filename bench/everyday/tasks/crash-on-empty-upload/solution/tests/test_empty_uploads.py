from tests.support import WorldCase

HEADS = {
    "readings": "meter,read_on,value\n",
    "tenants": "unit,name,moved_in\n",
    "tariffs": "kind;valid_from;unit_price;monthly_fee\n",
}


class EmptyUploads(WorldCase):
    def assertEmpty(self, kind, text):
        with self.subTest(kind, text=text):
            self.assertRefused(self.send(kind, text), 422, "empty_file")
            self.assertEqual(self.log()[-1], (kind, "refused", "empty_file", None, 0))

    def test_no_line_at_all(self):
        for kind in HEADS:
            for text in ("", "\n\r\n", "\ufeff", " \t\n"):
                self.assertEmpty(kind, text)

    def test_separators_and_remarks(self):
        self.assertEmpty("readings", ",,\n,,\n")
        self.assertEmpty("tenants", ",,\n,,\n")
        self.assertEmpty("tariffs", "# sheet 5\n;;;\n")

    def test_a_header_alone(self):
        for kind, head in HEADS.items():
            self.assertEmpty(kind, head)
            self.assertEmpty(kind, "\n" + head + "\n\n")
        self.assertEmpty("tariffs", HEADS["tariffs"] + "# nothing new\n")

    def test_the_tenants_stay(self):
        self.send("tenants", HEADS["tenants"] + "1,Orla Finch,2021-05-01\n")
        self.send("tenants", HEADS["tenants"])
        self.assertEqual([t["name"] for t in self.store.tenants("mill")], ["Orla Finch"])

    def test_the_checks_before_come_first(self):
        self.assertRefused(self.send("readings", "", who="rhea"), 403, "not_allowed")
        self.assertRefused(self.send("readings", "", site="kiln"), 409, "site_closed")
        self.assertRefused(self.send("readings", "", media="application/pdf"), 415, "wrong_type")
