"""Tests for the records."""
import unittest

from documents.models import Document, Template


class DocumentTest(unittest.TestCase):
    def test_round_trip(self):
        document = Document.from_dict({"document_id": "doc_1", "unknown": 1})
        self.assertEqual(Document.from_dict(document.to_dict()), document)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Document("doc_1").is_final())


class TemplateTest(unittest.TestCase):
    def test_round_trip(self):
        template = Template.from_dict({"template_id": "tem_1", "unknown": 1})
        self.assertEqual(Template.from_dict(template.to_dict()), template)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Template("tem_1").is_final())


if __name__ == "__main__":
    unittest.main()
