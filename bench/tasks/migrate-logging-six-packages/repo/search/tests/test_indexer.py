"""Tests for search.indexer."""
import unittest

from search import indexer

RECORDS = [{'doc_id': 'DOC-6190',
            'index': 'blog',
            'terms': 7,
            'score': 8000,
            'freshness': 'dropped',
            'lang': 'fr'},
           {'doc_id': 'DOC-4868',
            'index': 'staging',
            'terms': 5,
            'score': 2150,
            'freshness': 'stale',
            'lang': 'de'},
           {'doc_id': 'DOC-2590',
            'index': 'archive',
            'terms': 9,
            'score': 45600,
            'freshness': 'fresh',
            'lang': 'en'},
           {'doc_id': 'DOC-3286',
            'index': 'staging',
            'terms': 4,
            'score': 7725,
            'freshness': 'pending',
            'lang': 'en'},
           {'doc_id': 'DOC-2042',
            'index': 'help',
            'terms': 2,
            'score': 21950,
            'freshness': 'pending',
            'lang': 'en'},
           {'doc_id': 'DOC-4286',
            'index': 'staging',
            'terms': 4,
            'score': 39299,
            'freshness': 'stale',
            'lang': 'en'},
           {'doc_id': 'DOC-5955',
            'index': 'archive',
            'terms': 1,
            'score': 40899,
            'freshness': 'stale',
            'lang': 'en'},
           {'doc_id': 'DOC-0005',
            'index': 'help',
            'terms': 3,
            'score': 7000,
            'freshness': 'dropped',
            'lang': 'de'},
           {'doc_id': 'DOC-8352',
            'index': 'blog',
            'terms': 0,
            'score': 12325,
            'freshness': 'dropped',
            'lang': 'en'},
           {'doc_id': 'DOC-6234',
            'index': 'staging',
            'terms': 7,
            'score': 23300,
            'freshness': 'stale',
            'lang': 'en'}]


class IndexerTest(unittest.TestCase):
    def test_adjust_score_1(self):
        self.assertEqual(
            indexer.adjust_score(RECORDS[2:6], 90),
            [41040, 6953, 19755, 35369],
        )

    def test_adjust_score_2(self):
        self.assertEqual(
            indexer.adjust_score(RECORDS[1:7], 90),
            [1935, 41040, 6953, 19755, 35369, 36809],
        )

    def test_cap_docs_1(self):
        self.assertEqual(
            indexer.cap_docs(RECORDS[2:9], 6),
            [{'doc_id': 'DOC-3286',
              'freshness': 'pending',
              'index': 'staging',
              'lang': 'en',
              'score': 7725,
              'terms': 4},
             {'doc_id': 'DOC-2042',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'en',
              'score': 21950,
              'terms': 2},
             {'doc_id': 'DOC-4286',
              'freshness': 'stale',
              'index': 'staging',
              'lang': 'en',
              'score': 39299,
              'terms': 4},
             {'doc_id': 'DOC-5955',
              'freshness': 'stale',
              'index': 'archive',
              'lang': 'en',
              'score': 40899,
              'terms': 1},
             {'doc_id': 'DOC-0005',
              'freshness': 'dropped',
              'index': 'help',
              'lang': 'de',
              'score': 7000,
              'terms': 3},
             {'doc_id': 'DOC-8352',
              'freshness': 'dropped',
              'index': 'blog',
              'lang': 'en',
              'score': 12325,
              'terms': 0}],
        )

    def test_cap_docs_2(self):
        self.assertEqual(
            indexer.cap_docs(RECORDS[3:10], 3),
            [{'doc_id': 'DOC-2042',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'en',
              'score': 21950,
              'terms': 2},
             {'doc_id': 'DOC-5955',
              'freshness': 'stale',
              'index': 'archive',
              'lang': 'en',
              'score': 40899,
              'terms': 1},
             {'doc_id': 'DOC-0005',
              'freshness': 'dropped',
              'index': 'help',
              'lang': 'de',
              'score': 7000,
              'terms': 3},
             {'doc_id': 'DOC-8352',
              'freshness': 'dropped',
              'index': 'blog',
              'lang': 'en',
              'score': 12325,
              'terms': 0}],
        )

    def test_scale_score_1(self):
        self.assertEqual(
            indexer.scale_score(RECORDS[2:9], 125),
            [57000, 9656, 27438, 49124, 51124, 8750, 15406],
        )

    def test_scale_score_2(self):
        self.assertEqual(
            indexer.scale_score(RECORDS[2:7], 105),
            [47880, 8111, 23048, 41264, 42944],
        )

    def test_doc_problems_1(self):
        self.assertEqual(
            indexer.doc_problems({'doc_id': 'DOC-2590', 'index': 'archive', 'terms': 9, 'score': 45600, 'freshness': 'fresh', 'lang': 'en'}),
            [],
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            indexer.apply_updates(RECORDS[2:10], [{'doc_id': 'DOC-0005', 'score': 7500}, {'doc_id': 'DOC-0000', 'terms': 1}]),
            [{'doc_id': 'DOC-2590',
              'freshness': 'fresh',
              'index': 'archive',
              'lang': 'en',
              'score': 45600,
              'terms': 9},
             {'doc_id': 'DOC-3286',
              'freshness': 'pending',
              'index': 'staging',
              'lang': 'en',
              'score': 7725,
              'terms': 4},
             {'doc_id': 'DOC-2042',
              'freshness': 'pending',
              'index': 'help',
              'lang': 'en',
              'score': 21950,
              'terms': 2},
             {'doc_id': 'DOC-4286',
              'freshness': 'stale',
              'index': 'staging',
              'lang': 'en',
              'score': 39299,
              'terms': 4},
             {'doc_id': 'DOC-5955',
              'freshness': 'stale',
              'index': 'archive',
              'lang': 'en',
              'score': 40899,
              'terms': 1},
             {'doc_id': 'DOC-0005',
              'freshness': 'dropped',
              'index': 'help',
              'lang': 'de',
              'score': 7500,
              'terms': 3},
             {'doc_id': 'DOC-8352',
              'freshness': 'dropped',
              'index': 'blog',
              'lang': 'en',
              'score': 12325,
              'terms': 0},
             {'doc_id': 'DOC-6234',
              'freshness': 'stale',
              'index': 'staging',
              'lang': 'en',
              'score': 23300,
              'terms': 7}],
        )


if __name__ == "__main__":
    unittest.main()
