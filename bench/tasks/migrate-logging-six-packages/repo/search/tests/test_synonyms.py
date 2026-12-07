"""Tests for search.synonyms."""
import unittest

from search import synonyms

RECORDS = [{'doc_id': 'DOC-6634',
            'index': 'main',
            'terms': 6,
            'score': 41299,
            'freshness': 'pending',
            'lang': 'en'},
           {'doc_id': 'DOC-4757',
            'index': 'blog',
            'terms': 6,
            'score': 33825,
            'freshness': 'fresh',
            'lang': 'fr'},
           {'doc_id': 'DOC-1777',
            'index': 'archive',
            'terms': 1,
            'score': 47599,
            'freshness': 'stale',
            'lang': 'en'},
           {'doc_id': 'DOC-5711',
            'index': 'blog',
            'terms': 9,
            'score': 16450,
            'freshness': 'dropped',
            'lang': 'en'},
           {'doc_id': 'DOC-0567',
            'index': 'archive',
            'terms': 3,
            'score': 43050,
            'freshness': 'fresh',
            'lang': 'de'},
           {'doc_id': 'DOC-3717',
            'index': 'help',
            'terms': 9,
            'score': 4000,
            'freshness': 'dropped',
            'lang': 'en'},
           {'doc_id': 'DOC-5191',
            'index': 'help',
            'terms': 3,
            'score': 4025,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-1598',
            'index': 'archive',
            'terms': 8,
            'score': 20399,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-0162',
            'index': 'help',
            'terms': 1,
            'score': 55450,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-2115',
            'index': 'blog',
            'terms': 5,
            'score': 13599,
            'freshness': 'dropped',
            'lang': 'de'}]


class SynonymsTest(unittest.TestCase):
    def test_rollup_by_index_1(self):
        self.assertEqual(
            synonyms.rollup_by_index(RECORDS[3:7]),
            {'archive': {'score': 43050, 'terms': 3},
             'blog': {'score': 16450, 'terms': 9},
             'help': {'score': 8025, 'terms': 12}},
        )

    def test_move_stale_to_pending_1(self):
        self.assertEqual(
            synonyms.move_stale_to_pending(RECORDS[3:9], True),
            [],
        )

    def test_move_stale_to_pending_2(self):
        self.assertEqual(
            synonyms.move_stale_to_pending(RECORDS[2:7], False),
            [{'doc_id': 'DOC-1777',
              'freshness': 'pending',
              'index': 'archive',
              'lang': 'en',
              'score': 47599,
              'terms': 1},
             {'doc_id': 'DOC-5191',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'de',
              'score': 4025,
              'terms': 3}],
        )

    def test_flag_stale_1(self):
        self.assertEqual(
            synonyms.flag_stale(RECORDS[0:8], 'lee', 'fraud check'),
            2,
        )

    def test_flag_stale_2(self):
        self.assertEqual(
            synonyms.flag_stale(RECORDS[1:9], 'ops', 'customer request'),
            3,
        )

    def test_count_in_freshness_1(self):
        self.assertEqual(
            synonyms.count_in_freshness(RECORDS[0:4], 'stale'),
            1,
        )

    def test_index_summary_1(self):
        self.assertEqual(
            synonyms.index_summary(RECORDS[1:6], 'help'),
            {'average': 4000.0, 'count': 1},
        )

    def test_index_summary_2(self):
        self.assertEqual(
            synonyms.index_summary(RECORDS[0:10], 'nobody'),
            {'average': 0, 'count': 0},
        )


if __name__ == "__main__":
    unittest.main()
