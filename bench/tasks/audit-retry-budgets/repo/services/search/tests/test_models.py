"""Tests for the records."""
import unittest

from search.models import Query, Synonym


class QueryTest(unittest.TestCase):
    def test_round_trip(self):
        query = Query.from_dict({"query_id": "que_1", "unknown": 1})
        self.assertEqual(Query.from_dict(query.to_dict()), query)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Query("que_1").is_final())


class SynonymTest(unittest.TestCase):
    def test_round_trip(self):
        synonym = Synonym.from_dict({"synonym_id": "syn_1", "unknown": 1})
        self.assertEqual(Synonym.from_dict(synonym.to_dict()), synonym)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Synonym("syn_1").is_final())


if __name__ == "__main__":
    unittest.main()
