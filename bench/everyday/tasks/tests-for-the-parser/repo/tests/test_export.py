import csv
import io
import unittest

from pigeonhole.export import as_csv
from tests.helpers import case, message


class Export(unittest.TestCase):
    def rows(self, *cases):
        return list(csv.DictReader(io.StringIO(as_csv(cases))))

    def test_one_line_for_a_case(self):
        talk = [message("2026-03-02"), message("2026-03-04", "reply")]
        self.assertEqual(self.rows(case(tags=["water", "keys"], messages=talk)), [{
            "number": "WH-1001", "received": "2026-03-02 09:00", "mailbox": "office", "team": "office", "status": "open",
            "tags": "keys water", "messages": "2", "first_answer": "2026-03-04"}])

    def test_no_answer_yet(self):
        self.assertEqual(self.rows(case())[0]["first_answer"], "")

    def test_no_names_and_no_texts(self):
        text = as_csv([case(subject="Private matter")])
        for word in ("Ada", "moss", "Private", "Good morning"):
            self.assertNotIn(word, text)
