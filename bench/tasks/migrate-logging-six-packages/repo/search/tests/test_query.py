"""Tests for search.query."""
import unittest

from search import query

RECORDS = [{'doc_id': 'DOC-0247',
            'index': 'blog',
            'terms': 1,
            'score': 34600,
            'freshness': 'fresh',
            'lang': 'fr'},
           {'doc_id': 'DOC-1418',
            'index': 'blog',
            'terms': 3,
            'score': 5800,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-0805',
            'index': 'help',
            'terms': 0,
            'score': 30325,
            'freshness': 'pending',
            'lang': 'de'},
           {'doc_id': 'DOC-6224',
            'index': 'archive',
            'terms': 0,
            'score': 31399,
            'freshness': 'stale',
            'lang': 'fr'},
           {'doc_id': 'DOC-2640',
            'index': 'blog',
            'terms': 4,
            'score': 48800,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-1696',
            'index': 'archive',
            'terms': 0,
            'score': 37725,
            'freshness': 'pending',
            'lang': 'de'},
           {'doc_id': 'DOC-7737',
            'index': 'help',
            'terms': 8,
            'score': 59899,
            'freshness': 'fresh',
            'lang': 'en'},
           {'doc_id': 'DOC-3767',
            'index': 'archive',
            'terms': 3,
            'score': 20900,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-1389',
            'index': 'staging',
            'terms': 2,
            'score': 38899,
            'freshness': 'pending',
            'lang': 'en'},
           {'doc_id': 'DOC-6948',
            'index': 'blog',
            'terms': 0,
            'score': 44425,
            'freshness': 'pending',
            'lang': 'de'}]


class QueryTest(unittest.TestCase):
    def test_doc_ids_by_index_1(self):
        self.assertEqual(
            query.doc_ids_by_index(RECORDS[1:9]),
            {'archive': ['DOC-6224', 'DOC-1696', 'DOC-3767'],
             'blog': ['DOC-1418', 'DOC-2640'],
             'help': ['DOC-0805', 'DOC-7737'],
             'staging': ['DOC-1389']},
        )

    def test_rollup_by_index_1(self):
        self.assertEqual(
            query.rollup_by_index(RECORDS[3:8]),
            {'archive': {'score': 90024, 'terms': 3},
             'blog': {'score': 48800, 'terms': 4},
             'help': {'score': 59899, 'terms': 8}},
        )

    def test_doc_id_range_1(self):
        self.assertEqual(
            query.doc_id_range(RECORDS[2:6]),
            {'first': 'DOC-0805', 'last': 'DOC-6224'},
        )

    def test_doc_id_range_2(self):
        self.assertEqual(
            query.doc_id_range([]),
            {},
        )

    def test_flag_stale_1(self):
        self.assertEqual(
            query.flag_stale(RECORDS[3:7], 'ops', 'expired'),
            1,
        )

    def test_flag_stale_2(self):
        self.assertEqual(
            query.flag_stale(RECORDS[3:8], 'sam', 'duplicate'),
            1,
        )

    def test_cap_docs_1(self):
        self.assertEqual(
            query.cap_docs(RECORDS[0:6], 13000),
            [{'doc_id': 'DOC-1418',
              'freshness': 'dropped',
              'index': 'blog',
              'lang': 'de',
              'score': 5800,
              'terms': 3}],
        )

    def test_cap_docs_2(self):
        self.assertEqual(
            query.cap_docs(RECORDS[3:8], 25000),
            [{'doc_id': 'DOC-3767',
              'freshness': 'pending',
              'index': 'archive',
              'lang': 'fr',
              'score': 20900,
              'terms': 3}],
        )


if __name__ == "__main__":
    unittest.main()
