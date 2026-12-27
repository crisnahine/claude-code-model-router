from tests.support import WorldCase


class DocumentsUpload(WorldCase):
    def add(self, content, name="", media="application/pdf"):
        return self.send("documents", content, media=media, **{"X-File-Name": name})

    def test_a_document_comes_back_as_it_was(self):
        content = bytes(range(256)) * 3
        answer = self.add(content, "Contract Shop.pdf")
        self.assertEqual(answer.payload, {"rows": 1, "document": 1})
        back = self.ask("GET", "/sites/mill/documents/1", who="rhea")
        self.assertEqual((back.status, back.payload, back.content_type), (200, content, "application/pdf"))

    def test_names(self):
        for given, kept in (("C:\\papers\\meter 4.png", "meter 4.png"), ("../../etc/x.png", "x.png"), ("a<b>?.png", "ab.png"),
                            ("", "document-20261202-074500.png"), (" .. ", "document-20261202-074500.png")):
            with self.subTest(given):
                self.add(b"x", given, "image/png")
                self.assertEqual(self.store.documents("mill")[0]["name"], kept)

    def test_what_is_refused(self):
        self.assertRefused(self.add(b"PK", "plan.docx", "application/msword"), 415, "wrong_type")
        self.assertRefused(self.add(b"", "scan.pdf"), 422, "empty_file")
        self.assertRefused(self.add(b"x" * (2 * 1024 * 1024 + 1), "scan.pdf"), 413, "too_large")
        self.assertEqual([entry[2] for entry in self.log()], ["wrong_type", "empty_file", "too_large"])

    def test_a_document_of_another_site(self):
        self.add(b"x", "a.pdf")
        self.assertRefused(self.ask("GET", "/sites/kiln/documents/1"), 404, "unknown_document")
        self.assertRefused(self.ask("GET", "/sites/mill/documents/one"), 404, "unknown_document")
