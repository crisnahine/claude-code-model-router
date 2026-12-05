"""Tests for search.stats."""
import unittest

from search import stats

RECORDS = [{'doc_id': 'DOC-7692',
            'index': 'help',
            'terms': 6,
            'score': 32699,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-2007',
            'index': 'blog',
            'terms': 1,
            'score': 21250,
            'freshness': 'fresh',
            'lang': 'de'},
           {'doc_id': 'DOC-3583',
            'index': 'archive',
            'terms': 1,
            'score': 53050,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-1795',
            'index': 'main',
            'terms': 0,
            'score': 48999,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-1384',
            'index': 'main',
            'terms': 7,
            'score': 13199,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-4595',
            'index': 'archive',
            'terms': 8,
            'score': 35525,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-9504',
            'index': 'help',
            'terms': 9,
            'score': 20399,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-6617',
            'index': 'main',
            'terms': 9,
            'score': 26525,
            'freshness': 'stale',
            'lang': 'fr'},
           {'doc_id': 'DOC-5912',
            'index': 'help',
            'terms': 3,
            'score': 10900,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-5621',
            'index': 'staging',
            'terms': 0,
            'score': 56125,
            'freshness': 'pending',
            'lang': 'fr'}]


class StatsTest(unittest.TestCase):
    def test_most_terms_1(self):
        self.assertEqual(
            stats.most_terms(RECORDS[2:6], 1),
            ['DOC-4595'],
        )

    def test_doc_ids_by_index_1(self):
        self.assertEqual(
            stats.doc_ids_by_index(RECORDS[0:5]),
            {'archive': ['DOC-3583'],
             'blog': ['DOC-2007'],
             'help': ['DOC-7692'],
             'main': ['DOC-1795', 'DOC-1384']},
        )

    def test_index_summary_1(self):
        self.assertEqual(
            stats.index_summary(RECORDS[3:10], 'main'),
            {'average': 29574.333333333332, 'count': 3},
        )

    def test_index_summary_2(self):
        self.assertEqual(
            stats.index_summary(RECORDS[1:6], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_count_in_freshness_1(self):
        self.assertEqual(
            stats.count_in_freshness(RECORDS[3:9], 'dropped'),
            0,
        )

    def test_keep_allowed_lang_1(self):
        self.assertEqual(
            stats.keep_allowed_lang(RECORDS[1:9], ['de', 'fr']),
            [{'doc_id': 'DOC-2007',
              'freshness': 'fresh',
              'index': 'blog',
              'lang': 'de',
              'score': 21250,
              'terms': 1},
             {'doc_id': 'DOC-3583',
              'freshness': 'pending',
              'index': 'archive',
              'lang': 'fr',
              'score': 53050,
              'terms': 1},
             {'doc_id': 'DOC-1795',
              'freshness': 'stale',
              'index': 'main',
              'lang': 'de',
              'score': 48999,
              'terms': 0},
             {'doc_id': 'DOC-1384',
              'freshness': 'pending',
              'index': 'main',
              'lang': 'fr',
              'score': 13199,
              'terms': 7},
             {'doc_id': 'DOC-4595',
              'freshness': 'stale',
              'index': 'archive',
              'lang': 'de',
              'score': 35525,
              'terms': 8},
             {'doc_id': 'DOC-9504',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'fr',
              'score': 20399,
              'terms': 9},
             {'doc_id': 'DOC-6617',
              'freshness': 'stale',
              'index': 'main',
              'lang': 'fr',
              'score': 26525,
              'terms': 9},
             {'doc_id': 'DOC-5912',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'fr',
              'score': 10900,
              'terms': 3}],
        )

    def test_keep_allowed_lang_2(self):
        self.assertEqual(
            stats.keep_allowed_lang(RECORDS[2:8], ['de', 'en']),
            [{'doc_id': 'DOC-1795',
              'freshness': 'stale',
              'index': 'main',
              'lang': 'de',
              'score': 48999,
              'terms': 0},
             {'doc_id': 'DOC-4595',
              'freshness': 'stale',
              'index': 'archive',
              'lang': 'de',
              'score': 35525,
              'terms': 8}],
        )

    def test_review_freshness_1(self):
        self.assertEqual(
            stats.review_freshness(RECORDS[3:10]),
            7,
        )

    def test_review_freshness_2(self):
        self.assertEqual(
            stats.review_freshness(RECORDS[2:6]),
            4,
        )


if __name__ == "__main__":
    unittest.main()
