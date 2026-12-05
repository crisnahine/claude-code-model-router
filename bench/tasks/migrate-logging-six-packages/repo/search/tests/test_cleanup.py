"""Tests for search.cleanup."""
import unittest

from search import cleanup

RECORDS = [{'doc_id': 'DOC-7285',
            'index': 'blog',
            'terms': 4,
            'score': 51599,
            'freshness': 'stale',
            'lang': 'en'},
           {'doc_id': 'DOC-7355',
            'index': 'staging',
            'terms': 3,
            'score': 59000,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-3289',
            'index': 'help',
            'terms': 1,
            'score': 50525,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-8256',
            'index': 'archive',
            'terms': 2,
            'score': 18100,
            'freshness': 'fresh',
            'lang': 'de'},
           {'doc_id': 'DOC-6147',
            'index': 'staging',
            'terms': 8,
            'score': 40000,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-1639',
            'index': 'staging',
            'terms': 7,
            'score': 15825,
            'freshness': 'dropped',
            'lang': 'fr'},
           {'doc_id': 'DOC-6234',
            'index': 'help',
            'terms': 1,
            'score': 59400,
            'freshness': 'fresh',
            'lang': 'fr'},
           {'doc_id': 'DOC-1326',
            'index': 'staging',
            'terms': 0,
            'score': 37025,
            'freshness': 'pending',
            'lang': 'de'},
           {'doc_id': 'DOC-7098',
            'index': 'archive',
            'terms': 2,
            'score': 15325,
            'freshness': 'pending',
            'lang': 'fr'},
           {'doc_id': 'DOC-3933',
            'index': 'help',
            'terms': 1,
            'score': 23350,
            'freshness': 'pending',
            'lang': 'fr'}]


class CleanupTest(unittest.TestCase):
    def test_by_score_1(self):
        self.assertEqual(
            cleanup.by_score(RECORDS[0:6]),
            [{'doc_id': 'DOC-7355',
              'freshness': 'dropped',
              'index': 'staging',
              'lang': 'de',
              'score': 59000,
              'terms': 3},
             {'doc_id': 'DOC-7285',
              'freshness': 'stale',
              'index': 'blog',
              'lang': 'en',
              'score': 51599,
              'terms': 4},
             {'doc_id': 'DOC-3289',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'fr',
              'score': 50525,
              'terms': 1},
             {'doc_id': 'DOC-6147',
              'freshness': 'stale',
              'index': 'staging',
              'lang': 'de',
              'score': 40000,
              'terms': 8},
             {'doc_id': 'DOC-8256',
              'freshness': 'fresh',
              'index': 'archive',
              'lang': 'de',
              'score': 18100,
              'terms': 2},
             {'doc_id': 'DOC-1639',
              'freshness': 'dropped',
              'index': 'staging',
              'lang': 'fr',
              'score': 15825,
              'terms': 7}],
        )

    def test_rollup_by_index_1(self):
        self.assertEqual(
            cleanup.rollup_by_index(RECORDS[0:9]),
            {'archive': {'score': 33425, 'terms': 4},
             'blog': {'score': 51599, 'terms': 4},
             'help': {'score': 109925, 'terms': 2},
             'staging': {'score': 151850, 'terms': 18}},
        )

    def test_find_doc_1(self):
        self.assertEqual(
            cleanup.find_doc(RECORDS[1:5], 'DOC-6147'),
            {'doc_id': 'DOC-6147',
             'freshness': 'stale',
             'index': 'staging',
             'lang': 'de',
             'score': 40000,
             'terms': 8},
        )

    def test_find_doc_2(self):
        self.assertEqual(
            cleanup.find_doc(RECORDS[0:5], 'DOC-0000'),
            None,
        )

    def test_count_in_freshness_1(self):
        self.assertEqual(
            cleanup.count_in_freshness(RECORDS[1:10], 'pending'),
            4,
        )

    def test_total_by_lang_1(self):
        self.assertEqual(
            cleanup.total_by_lang(RECORDS[2:7]),
            {'de': 58100, 'fr': 125750},
        )

    def test_total_by_lang_2(self):
        self.assertEqual(
            cleanup.total_by_lang(RECORDS[1:10]),
            {'de': 154125, 'fr': 164425},
        )

    def test_over_terms_1(self):
        self.assertEqual(
            cleanup.over_terms(RECORDS[2:9], 5),
            ['DOC-6147', 'DOC-1639'],
        )

    def test_over_terms_2(self):
        self.assertEqual(
            cleanup.over_terms(RECORDS[3:9], 9),
            [],
        )


if __name__ == "__main__":
    unittest.main()
