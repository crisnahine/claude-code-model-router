"""Tests for search.ranking."""
import unittest

from search import ranking

RECORDS = [{'doc_id': 'DOC-1507',
            'index': 'main',
            'terms': 7,
            'score': 21599,
            'freshness': 'stale',
            'lang': 'en'},
           {'doc_id': 'DOC-8198',
            'index': 'main',
            'terms': 1,
            'score': 37725,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-9244',
            'index': 'archive',
            'terms': 9,
            'score': 42200,
            'freshness': 'fresh',
            'lang': 'fr'},
           {'doc_id': 'DOC-2164',
            'index': 'help',
            'terms': 7,
            'score': 33799,
            'freshness': 'dropped',
            'lang': 'fr'},
           {'doc_id': 'DOC-6214',
            'index': 'help',
            'terms': 9,
            'score': 1750,
            'freshness': 'pending',
            'lang': 'en'},
           {'doc_id': 'DOC-7908',
            'index': 'help',
            'terms': 4,
            'score': 50399,
            'freshness': 'fresh',
            'lang': 'de'},
           {'doc_id': 'DOC-7063',
            'index': 'help',
            'terms': 3,
            'score': 22500,
            'freshness': 'fresh',
            'lang': 'fr'},
           {'doc_id': 'DOC-0038',
            'index': 'archive',
            'terms': 9,
            'score': 12325,
            'freshness': 'stale',
            'lang': 'en'},
           {'doc_id': 'DOC-2218',
            'index': 'staging',
            'terms': 7,
            'score': 18799,
            'freshness': 'fresh',
            'lang': 'en'},
           {'doc_id': 'DOC-4416',
            'index': 'staging',
            'terms': 8,
            'score': 525,
            'freshness': 'stale',
            'lang': 'de'}]


class RankingTest(unittest.TestCase):
    def test_rollup_by_index_1(self):
        self.assertEqual(
            ranking.rollup_by_index(RECORDS[0:4]),
            {'archive': {'score': 42200, 'terms': 9},
             'help': {'score': 33799, 'terms': 7},
             'main': {'score': 59324, 'terms': 8}},
        )

    def test_total_by_lang_1(self):
        self.assertEqual(
            ranking.total_by_lang(RECORDS[1:5]),
            {'en': 1750, 'fr': 113724},
        )

    def test_total_by_lang_2(self):
        self.assertEqual(
            ranking.total_by_lang(RECORDS[3:8]),
            {'de': 50399, 'en': 14075, 'fr': 56299},
        )

    def test_count_by_freshness_1(self):
        self.assertEqual(
            ranking.count_by_freshness(RECORDS[0:9]),
            {'dropped': 1, 'fresh': 4, 'pending': 2, 'stale': 2},
        )

    def test_count_by_freshness_2(self):
        self.assertEqual(
            ranking.count_by_freshness(RECORDS[3:9]),
            {'dropped': 1, 'fresh': 3, 'pending': 1, 'stale': 1},
        )

    def test_parse_terms_1(self):
        self.assertEqual(
            ranking.parse_terms([' 7 ', 'ten', '0', '-4', '3']),
            [7, 0, -4, 3],
        )

    def test_parse_terms_2(self):
        self.assertEqual(
            ranking.parse_terms(['3', '', '-4', ' 7 ', '12']),
            [3, -4, 7, 12],
        )

    def test_doc_problems_1(self):
        self.assertEqual(
            ranking.doc_problems({'doc_id': 'DOC-1507', 'index': 'main', 'terms': -1, 'score': 21599, 'freshness': 'unknown', 'lang': 'en'}),
            ['negative terms', 'unknown freshness'],
        )


if __name__ == "__main__":
    unittest.main()
